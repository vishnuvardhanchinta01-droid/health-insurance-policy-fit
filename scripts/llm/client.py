"""One LLM client for the whole project: generate() and chat_with_tools().

Providers: gemini (REST), anthropic (REST), ollama (REST), claude_cli (the `claude` program, no API key), fake (tests).
Choice: env LLM_PROVIDER, else gemini, anthropic, ollama in that order. Models: env LLM_MODEL, bulk calls LLM_MODEL_BULK.
Every call is cached in data/llm_cache/ (key = provider, model, sha256 of the whole request), so a rerun is free.
Calls are sequential, retried with exponential backoff on HTTP 429, and counted in eval/phase7/usage.csv.
Keys are read from the environment only and are never printed, logged or written.
NOTE: claude_cli draws on the same subscription allowance as interactive Claude Code sessions.
"""
import csv
import hashlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE = ROOT / "data/llm_cache"
USAGE = ROOT / "eval/phase7/usage.csv"
USAGE_COLS = ["time", "run", "provider", "model", "cached", "in_tokens", "out_tokens", "seconds", "cli_count"]
CLI_BUDGET_DEFAULT = 120      # hard budget of uncached claude_cli calls (env LLM_MAX_CALLS); the count is kept in usage.csv, so it spans processes

DEFAULT_MODELS = {"anthropic": ("claude-sonnet-5-5", "claude-haiku-5-5"), "gemini": ("gemini-3.8-flash", "gemini-3.8-flash"),
                  "ollama": ("llama3.1", "llama3.1"), "claude_cli": ("sonnet", "haiku"), "fake": ("fake", "fake")}
RUN = {"name": os.environ.get("LLM_RUN", "adhoc"), "calls": 0, "max_calls": None, "sleep": 0, "salt": None}


class MaxCallsReached(Exception):
    """Raised when --max-calls is used up; rerunning continues from the cache."""


class BudgetReached(MaxCallsReached):
    """The claude_cli budget (LLM_MAX_CALLS) is used up. Callers save what they have, report done/remaining and stop; raise the budget to continue."""


class LimitReached(Exception):
    """claude_cli reported a usage or rate limit. Never retried: stop and let the owner check /usage."""


class LLMError(Exception):
    pass


class RateLimited(Exception):
    pass


def set_run(name, max_calls=None):
    RUN.update(name=name, calls=0, max_calls=max_calls)


def set_salt(salt=None):
    """Repeat runs: while a salt is set (e.g. "run2"), it is part of every cache key, so the same request is sampled again instead of read from the cache.
    None (the default) leaves all keys exactly as they were."""
    RUN["salt"] = salt


def pick_provider(provider=None):
    if provider:
        return provider
    p = os.environ.get("LLM_PROVIDER")
    if p:
        return p
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    return "ollama"


def pick_model(provider, model=None, bulk=False):
    """Explicit model > env (only for the env-chosen provider, so a judge on another provider gets its own default) > provider default."""
    if model:
        return model
    if provider == pick_provider(None):
        env = (os.environ.get("LLM_MODEL_BULK") if bulk else None) or os.environ.get("LLM_MODEL")
        if env:
            return env
    d = DEFAULT_MODELS[provider]
    return d[1] if bulk else d[0]


def cli_budget():
    return int(os.environ.get("LLM_MAX_CALLS", CLI_BUDGET_DEFAULT))


def cli_count():
    """Uncached claude_cli calls so far = the last cli_count value in usage.csv (rows of other providers leave it empty)."""
    if not USAGE.exists():
        return 0
    last = 0
    with open(USAGE, newline="") as f:
        for r in csv.DictReader(f):
            if r.get("cli_count"):
                last = int(r["cli_count"])
    return last


def _log_usage(provider, model, cached, tin, tout, secs, count=""):
    USAGE.parent.mkdir(parents=True, exist_ok=True)
    new = not USAGE.exists()
    with open(USAGE, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(USAGE_COLS)
        w.writerow([time.strftime("%Y-%m-%dT%H:%M:%S"), RUN["name"], provider, model, int(cached), tin, tout, round(secs, 2), count])


def _key(provider, model, payload):
    return hashlib.sha256(json.dumps([provider, model, payload], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _cached_call(provider, model, payload, fn):
    """fn() -> (result dict, in_tokens, out_tokens). Cached on disk; a hit costs nothing and is logged with cached=1."""
    k = _key(provider, model, payload if RUN.get("salt") is None else [payload, "salt", RUN["salt"]])
    f = CACHE / provider / f"{k}.json"
    if f.exists():
        _log_usage(provider, model, True, 0, 0, 0)
        return json.loads(f.read_text())
    if RUN["max_calls"] is not None and RUN["calls"] >= RUN["max_calls"]:
        raise MaxCallsReached(f"--max-calls {RUN['max_calls']} reached; rerun to continue from the cache")
    cli = provider == "claude_cli"
    if cli and cli_count() >= cli_budget():
        raise BudgetReached(f"claude_cli budget LLM_MAX_CALLS={cli_budget()} reached ({cli_count()} uncached calls in {USAGE.name}); raise it to continue")
    t0 = time.time()
    delay = 2.0
    tries = 1 if cli else int(os.environ.get("LLM_MAX_TRIES", 6))     # claude_cli: a limit error is never retried
    try:
        for attempt in range(tries):
            try:
                res, tin, tout = fn()
                break
            except RateLimited:
                if cli:
                    raise LimitReached("claude_cli reported a usage/rate limit; stopping. Check /usage, then resume (cached items are not re-run)")
                if attempt == tries - 1:
                    raise LLMError(f"still rate limited after {tries} tries")
                time.sleep(RUN["sleep"] or delay)
                delay = min(delay * 2, 120)
    except Exception:
        if cli:     # a launched call that failed still counts: it may have used allowance
            _log_usage(provider, model, False, 0, 0, time.time() - t0, cli_count() + 1)
        raise
    RUN["calls"] += 1
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(res, ensure_ascii=False))
    _log_usage(provider, model, False, tin, tout, time.time() - t0, cli_count() + 1 if cli else "")
    return res


# ---------------- adapters: each returns (result, in_tokens, out_tokens) ----------------
def _gemini_post(model, body):
    import requests
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise LLMError("GEMINI_API_KEY is not set")
    try:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"x-goog-api-key": key}, json=body, timeout=120)
    except requests.exceptions.Timeout:
        raise RateLimited()      # an overloaded model hangs instead of answering: back off and retry like a 429
    if r.status_code in (429, 503):
        raise RateLimited()
    if r.status_code != 200:
        raise LLMError(f"gemini HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def _gemini_generate(system, user, schema, temperature, model):
    body = {"contents": [{"role": "user", "parts": [{"text": user}]}], "generationConfig": {"temperature": temperature}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if schema:     # {"type": "object"} alone = JSON mode without a schema (free-form keys, e.g. one verdict per item id)
        body["generationConfig"].update(responseMimeType="application/json")
        if schema != {"type": "object"}:
            body["generationConfig"]["responseSchema"] = _gemini_schema(schema)
    j = _gemini_post(model, body)
    try:
        text = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError):
        raise LLMError(f"gemini returned no text: {str(j)[:200]}")
    u = j.get("usageMetadata", {})
    return {"text": text}, u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0)


def _gemini_schema(s):
    """Gemini accepts a subset of JSON schema: drop keys it rejects."""
    if isinstance(s, dict):
        return {k: _gemini_schema(v) for k, v in s.items() if k not in ("additionalProperties", "$schema", "default")}
    if isinstance(s, list):
        return [_gemini_schema(x) for x in s]
    return s


def _gemini_tools(messages, tools, model):
    contents = []
    for m in messages:
        if m["role"] == "user":
            contents.append({"role": "user", "parts": [{"text": m["content"]}]})
        elif m["role"] == "assistant":
            parts = [{"text": m["content"]}] if m.get("content") else []
            parts += [{"functionCall": {"name": c["name"], "args": c["input"]}} for c in m.get("tool_calls", [])]
            contents.append({"role": "model", "parts": parts})
        elif m["role"] == "tool":
            contents.append({"role": "user", "parts": [{"functionResponse": {"name": m["name"], "response": {"result": m["content"]}}}]})
    body = {"contents": contents, "tools": [{"functionDeclarations": [{"name": t["name"], "description": t["description"], "parameters": _gemini_schema(t["input_schema"])} for t in tools]}],
            "generationConfig": {"temperature": 0}}
    j = _gemini_post(model, body)
    parts = j["candidates"][0]["content"].get("parts", [])
    u = j.get("usageMetadata", {})
    return {"text": "".join(p.get("text", "") for p in parts), "tool_calls": [{"name": p["functionCall"]["name"], "input": p["functionCall"].get("args", {})} for p in parts if "functionCall" in p]}, \
        u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0)


def _anthropic_post(body):
    import requests
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise LLMError("ANTHROPIC_API_KEY is not set")
    r = requests.post("https://api.anthropic.com/v1/messages", headers={"x-api-key": key, "anthropic-version": "2023-06-01"}, json=body, timeout=120)
    if r.status_code in (429, 503):
        raise RateLimited()
    if r.status_code != 200:
        raise LLMError(f"anthropic HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def _anthropic_generate(system, user, schema, temperature, model):
    if schema:
        user += "\n\nReply with ONE JSON object matching this schema and nothing else:\n" + json.dumps(schema)
    body = {"model": model, "max_tokens": 4096, "temperature": temperature, "messages": [{"role": "user", "content": user}]}
    if system:
        body["system"] = system
    j = _anthropic_post(body)
    return {"text": "".join(b.get("text", "") for b in j["content"])}, j["usage"]["input_tokens"], j["usage"]["output_tokens"]


def _anthropic_tools(messages, tools, model):
    msgs = []
    for m in messages:
        if m["role"] == "user":
            msgs.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
            blocks += [{"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["input"]} for c in m.get("tool_calls", [])]
            msgs.append({"role": "assistant", "content": blocks})
        elif m["role"] == "tool":
            msgs.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": m["id"], "content": m["content"]}]})
    j = _anthropic_post({"model": model, "max_tokens": 4096, "temperature": 0, "messages": msgs, "tools": tools})
    return {"text": "".join(b.get("text", "") for b in j["content"] if b["type"] == "text"),
            "tool_calls": [{"id": b["id"], "name": b["name"], "input": b["input"]} for b in j["content"] if b["type"] == "tool_use"]}, j["usage"]["input_tokens"], j["usage"]["output_tokens"]


def _ollama_post(body):
    import requests
    r = requests.post(os.environ.get("OLLAMA_HOST", "http://localhost:11434") + "/api/chat", json=body, timeout=600)
    if r.status_code != 200:
        raise LLMError(f"ollama HTTP {r.status_code}")
    return r.json()


def _ollama_generate(system, user, schema, temperature, model):
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
    body = {"model": model, "messages": msgs, "stream": False, "options": {"temperature": temperature}}
    if schema:
        body["format"] = schema
    j = _ollama_post(body)
    return {"text": j["message"]["content"]}, j.get("prompt_eval_count", 0), j.get("eval_count", 0)


def _ollama_tools(messages, tools, model):
    msgs = []
    for m in messages:
        if m["role"] == "assistant":
            msgs.append({"role": "assistant", "content": m.get("content", ""), "tool_calls": [{"function": {"name": c["name"], "arguments": c["input"]}} for c in m.get("tool_calls", [])]})
        elif m["role"] == "tool":
            msgs.append({"role": "tool", "content": m["content"], "tool_name": m["name"]})
        else:
            msgs.append({"role": m["role"], "content": m["content"]})
    j = _ollama_post({"model": model, "messages": msgs, "stream": False, "options": {"temperature": 0},
                      "tools": [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}} for t in tools]})
    m = j["message"]
    return {"text": m.get("content", ""), "tool_calls": [{"name": c["function"]["name"], "input": c["function"]["arguments"]} for c in m.get("tool_calls", [])]}, j.get("prompt_eval_count", 0), j.get("eval_count", 0)


def _cli_run(prompt, system, schema, model):
    """claude -p in an EMPTY temp directory: no CLAUDE.md, hooks or project files. No API key; uses the Claude Code login."""
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", model, "--tools", "", "--no-session-persistence", "--disable-slash-commands"]
    if system:
        cmd += ["--append-system-prompt", system]
    if schema and schema != {"type": "object"}:     # a property-less object schema makes the model answer {}; the prompt already asks for JSON
        cmd += ["--json-schema", json.dumps(schema)]
    with tempfile.TemporaryDirectory() as d:
        p = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=600)
    both = (p.stderr + p.stdout).lower()
    if "limit" in both and ("rate" in both or "usage" in both or "session" in both or "resets" in both) and (p.returncode != 0 or '"is_error":true' in both.replace(" ", "")):
        raise RateLimited()
    try:
        j = json.loads(p.stdout)
    except json.JSONDecodeError:
        raise LLMError(f"claude_cli gave no JSON (exit {p.returncode})")
    if j.get("is_error"):
        raise LLMError("claude_cli error: " + str(j.get("result"))[:200])
    u = j.get("usage", {})
    tin = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
    out = j.get("structured_output")
    text = json.dumps(out, ensure_ascii=False) if out is not None else j.get("result", "")
    return {"text": text}, tin, u.get("output_tokens", 0)


def _cli_generate(system, user, schema, temperature, model):
    return _cli_run(user, system, schema, model)


TOOL_PROTOCOL = ("You can call tools. Reply with exactly ONE JSON object and nothing else: either "
                 '{"action":"tool","name":"<tool name>","input":{...}} to call a tool, or {"action":"final","answer":"<text>"} when done.\nTools:\n')


def _cli_tools(messages, tools, model):
    system = TOOL_PROTOCOL + json.dumps([{"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]} for t in tools])
    convo = []
    for m in messages:
        if m["role"] == "user":
            convo.append("USER: " + m["content"])
        elif m["role"] == "assistant":
            convo.append("ASSISTANT: " + (m.get("content") or json.dumps({"action": "tool", "name": m["tool_calls"][0]["name"], "input": m["tool_calls"][0]["input"]})))
        else:
            convo.append(f"TOOL RESULT ({m['name']}): {m['content']}")
    res, tin, tout = _cli_run("\n\n".join(convo) + "\n\nYour next JSON reply:", system, None, model)
    return {"text": res["text"], "tool_calls": []}, tin, tout


ADAPTERS = {"gemini": (_gemini_generate, _gemini_tools), "anthropic": (_anthropic_generate, _anthropic_tools), "ollama": (_ollama_generate, _ollama_tools),
            "claude_cli": (_cli_generate, _cli_tools)}


class FakeProvider:
    """No network. script = list of replies (str, or dict for chat_with_tools) returned in order; calls records the requests."""
    script, calls = [], []

    @classmethod
    def reset(cls, script):
        cls.script, cls.calls = list(script), []

    @classmethod
    def next(cls, request):
        cls.calls.append(request)
        if not cls.script:
            raise LLMError("FakeProvider script is empty")
        return cls.script.pop(0)


def _fake_generate(system, user, schema, temperature, model):
    r = FakeProvider.next({"system": system, "user": user})
    return {"text": r}, 1, 1


def _fake_tools(messages, tools, model):
    r = FakeProvider.next({"messages": messages})
    return (r if isinstance(r, dict) else {"text": r, "tool_calls": []}), 1, 1


ADAPTERS["fake"] = (_fake_generate, _fake_tools)


def _parse_json(text):
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[4:] if t.lower().startswith("json") else t
    a, b = t.find("{"), t.rfind("}")
    if a >= 0 and b > a:
        t = t[a:b + 1]
    return json.loads(t)


# ---------------- public API ----------------
def generate(system, user, json_schema=None, temperature=0, provider=None, model=None, bulk=False):
    """Returns text; with json_schema returns a parsed dict (one retry with a repair hint if the reply is not valid JSON)."""
    prov = pick_provider(provider)
    mod = pick_model(prov, model, bulk)
    gen = ADAPTERS[prov][0]
    attempt_user = user
    for attempt in range(2):
        payload = {"system": system, "user": attempt_user, "schema": json_schema, "t": temperature}
        res = _cached_call(prov, mod, payload, lambda: gen(system, attempt_user, json_schema, temperature, mod))
        if not json_schema:
            return res["text"]
        try:
            return _parse_json(res["text"])
        except json.JSONDecodeError:
            attempt_user = user + "\n\nYour previous reply was not valid JSON. Reply with ONE valid JSON object only."
    raise LLMError("reply was not valid JSON after one retry")


def chat_with_tools(messages, tools, provider=None, model=None):
    """One model turn. messages: [{role: user|assistant|tool, content, tool_calls?, name?, id?}], tools: [{name, description, input_schema}].
    Returns {"text": str, "tool_calls": [{"name", "input", "id"?}], "final": bool}. claude_cli emulates tool calls with a JSON protocol and retries once if malformed."""
    prov = pick_provider(provider)
    mod = pick_model(prov, model)
    fn = ADAPTERS[prov][1]
    names = {t["name"]: t for t in tools}
    for attempt in range(2):
        msgs = messages if attempt == 0 else messages + [{"role": "user", "content": "Your previous reply was malformed. Reply with ONE JSON object: a tool call or a final answer, using only the listed tools."}]
        res = _cached_call(prov, mod, {"messages": msgs, "tools": tools}, lambda: fn(msgs, tools, mod))
        if prov != "claude_cli" or res.get("tool_calls"):
            res = dict(res)
            res["final"] = not res.get("tool_calls")
            return res
        try:
            j = _parse_json(res["text"])
            if j.get("action") == "tool" and j.get("name") in names and isinstance(j.get("input"), dict):
                return {"text": "", "tool_calls": [{"name": j["name"], "input": j["input"]}], "final": False}
            if j.get("action") == "final" and "answer" in j:
                return {"text": str(j["answer"]), "tool_calls": [], "final": True}
        except (json.JSONDecodeError, AttributeError):
            pass
    raise LLMError("tool reply malformed after one retry")
