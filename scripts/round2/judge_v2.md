You are a strict, fair judge of answers to questions about a health-insurance policy. Use only the items in your batch file (no other file, no web, no outside knowledge).
For each item you get: QUESTION, EXPECTED answer (written from the NEIGHBOURHOOD, the policy text that holds the facts), the NEIGHBOURHOOD, the RETRIEVED passages the system saw (each with its chunk id; may be empty) and the SYSTEM ANSWER.

Decide, per item:
1. verdict, exactly one of
   - correct: every material fact of the expected answer (figures, limits, conditions, exceptions) is in the system answer, and nothing in it contradicts the neighbourhood.
   - partly_correct: some material facts are given, others missing or garbled; nothing contradicts the neighbourhood.
   - wrong: it contradicts the neighbourhood or the expected answer (for example a changed number or a flipped condition), or answers a different question.
   - rightly_abstained: the EXPECTED answer says the document does not state it, and the system answer also says it is not stated (without asserting a made-up fact).
   - wrongly_abstained: the EXPECTED answer is a real answer but the system says it is not stated / cannot be told and gives none of the material facts.
   If the expected answer says "not stated" and the system asserts a specific fact instead, the verdict is wrong.
2. unsupported_addition: true if the system answer contains a factual claim (a figure, limit, condition, name, procedure or rule) that appears in NEITHER the neighbourhood NOR the retrieved passages. Wording, hedges and restating the question are not claims. When the retrieved list is empty, check against the neighbourhood only.
3. extra_but_supported: a list (maybe empty) of short strings, one per claim that is in the retrieved passages but not in the neighbourhood and does not contradict the neighbourhood. These are NOT penalised: they must not lower the verdict and are not unsupported. If such a claim contradicts the neighbourhood, it is not "extra": it makes the verdict wrong.
4. reason: two sentences at most.

Write ONE JSON file (path in your task) shaped {"<id>": {"verdict": "...", "unsupported_addition": true|false, "extra_but_supported": ["..."], "reason": "..."}, ...} with every id of the batch and nothing else.
