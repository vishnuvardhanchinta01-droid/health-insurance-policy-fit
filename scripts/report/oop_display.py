"""How an out-of-pocket result is worded in the reports (no LLM, no arithmetic here: only the engine's numbers are shown).

If the engine could not apply a rule because the value lives in the Policy Schedule (room-rent limit, deductible,
co-payment, maternity amount, sub-limit amount), the result is NOT exact, and the headline must not look like a payout:
only the list of missing values is shown, plus the best case where none of those limits applies. A result that is exact
(all values supplied to the engine) shows the figures plainly."""


def missing_values(r):
    """Short names of the unresolved items, e.g. 'room-rent limit / proportionate deduction', 'co-payment'."""
    return [u.split(":")[0].strip() for u in r["unresolved"]]


def is_unresolved_ok(r):
    """True for a result that has numbers but cannot be exact (status ok, some value missing)."""
    return r["status"] == "ok" and not r["exact"]


def headline(r, fig):
    """One line for a result. fig(amount) formats and records a rupee figure (the report's d.fig wrapper)."""
    if r["status"] == "excluded":
        return f"Result: the claim is **not payable**: insurer pays {fig(0)}, person pays {fig(r['person_pays'])}."
    if r["status"] == "unresolved_eligibility":
        return f"Result: **cannot be resolved from the documents.** If the claim is accepted the insurer pays at most {fig(r['insurer_pays_if_covered'])}."
    if is_unresolved_ok(r):
        return (f"Result: **Depends on your Policy Schedule:** {'; '.join(missing_values(r))}. "
                f"Best case, if none of these limits applies: insurer pays {fig(r['insurer_pays'])}, you pay {fig(r['person_pays'])}.")
    return f"Result: insurer pays {fig(r['insurer_pays'])}, person pays {fig(r['person_pays'])}."


def table_cells(r, fig):
    """(insurer cell, person cell, unresolved cell) for the comparison table."""
    if r["status"] == "unresolved_eligibility":
        return f"unresolved (at most {fig(r['insurer_pays_if_covered'])})", "unresolved", "; ".join(missing_values(r)) or "none"
    if is_unresolved_ok(r):
        return f"best case {fig(r['insurer_pays'])}", f"best case {fig(r['person_pays'])}", "Depends on your Policy Schedule: " + "; ".join(missing_values(r))
    return fig(r["insurer_pays"]), fig(r["person_pays"]), "none"


def sanity_value(r):
    if is_unresolved_ok(r):
        return f"depends on Policy Schedule ({'; '.join(missing_values(r))}); best case insurer {r['insurer_pays']} person {r['person_pays']}"
    return f"insurer {r['insurer_pays']} person {r['person_pays']} exact {r['exact']}"
