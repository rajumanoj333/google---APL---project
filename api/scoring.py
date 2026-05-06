from state import Bowler, Decision, OverResult


_KNOWN_SPINNER_KEYWORDS = (
    "spin", "chahal", "ashwin", "jadeja", "rashid", "kuldeep",
    "axar", "moeen", "maharaj", "shamsi", "noor", "santner",
)


def archetype_for(name: str, role: str = "") -> str:
    n = (name or "").lower()
    r = (role or "").lower()
    if "spin" in r:
        return "spin"
    if any(k in n for k in _KNOWN_SPINNER_KEYWORDS):
        return "spin"
    return "pace"


def score_decision(
    decision: Decision,
    actual: OverResult,
    fan_bowler: Bowler,
    actual_archetype: str,
) -> tuple[int, dict[str, int]]:
    breakdown: dict[str, int] = {}

    if decision.bowler_id == actual.bowler_id:
        breakdown["bowler_exact"] = 30
    elif fan_bowler.archetype == actual_archetype:
        breakdown["bowler_archetype"] = 10

    if actual.runs <= 6:
        breakdown["economical_over"] = 10
    if actual.wickets >= 1:
        breakdown["wicket_over"] = 20

    f = decision.field
    if actual.wickets >= 1 and f == "aggressive":
        breakdown["field_aggressive"] = 10
    elif 7 <= actual.runs <= 11 and f == "balanced":
        breakdown["field_balanced"] = 10
    elif actual.runs <= 6 and f == "defensive":
        breakdown["field_defensive"] = 10

    return sum(breakdown.values()), breakdown
