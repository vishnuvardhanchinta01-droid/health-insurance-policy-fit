"""Input checks for the cost engine. A wrong input raises InputError with a clear message instead of giving a wrong number
(for example copay_pct=20 instead of 0.2 used to give a negative insurer payout)."""
import rules_config as rc

POLICIES = ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire")
CLAIM_TYPES = ("illness", "accident", "maternity")
SCHEDULE_KEYS = ("eligible_room_rent_per_day", "copay_pct", "deductible", "maternity_limit", "sublimits")


class InputError(ValueError):
    pass


def _num(name, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise InputError(f"{name} must be a number, got {v!r}")
    if v != v:
        raise InputError(f"{name} is NaN")
    return v


def policy(v):
    if v not in POLICIES:
        raise InputError(f"unknown policy id {v!r}; known: {', '.join(POLICIES)}")


def fraction(name, v):
    if not 0 <= _num(name, v) <= 1:
        raise InputError(f"{name} must be a fraction between 0 and 1 (for 20% pass 0.2), got {v!r}")


def amount(name, v):
    if _num(name, v) < 0:
        raise InputError(f"{name} must be at least 0, got {v!r}")


def age(name, v):
    if not 0 <= _num(name, v) <= 120:
        raise InputError(f"{name} must be between 0 and 120, got {v!r}")


def days(name, v):
    amount(name, v)


def zone(pol, z):
    spec = rc.ZONES[pol]
    ok = {"all"} if spec.get("all_zones") else set(spec.get("cities", {})) | {spec["default"]}
    if z not in ok:
        raise InputError(f"unknown zone {z!r} for {pol}; known: {', '.join(sorted(ok))}")


def schedule(s):
    if not isinstance(s, dict):
        raise InputError("schedule must be a dict")
    for k in s:
        if k not in SCHEDULE_KEYS:
            raise InputError(f"unknown schedule key {k!r}; known: {', '.join(SCHEDULE_KEYS)}")
    if "copay_pct" in s:
        fraction("schedule copay_pct", s["copay_pct"])
    for k in ("eligible_room_rent_per_day", "deductible", "maternity_limit"):
        if k in s:
            amount(f"schedule {k}", s[k])
    for k, v in s.get("sublimits", {}).items():
        amount(f"schedule sublimit {k}", v)
