"""Route summaries and ranking."""

from .risk import Level


def covered_miles(checkpoints: list[dict], total_miles: float) -> list[float]:
    """Each checkpoint stands for the road halfway to its neighbours, so the shares add up to the route length."""
    miles = [c["mile"] for c in checkpoints]
    edges = [0.0] + [(a + b) / 2 for a, b in zip(miles, miles[1:])] + [total_miles]
    return [end - start for start, end in zip(edges, edges[1:])]


def summarize(checkpoints: list[dict], total_miles: float, duration_hours: float) -> dict:
    shares = covered_miles(checkpoints, total_miles)
    by_level = {level: 0.0 for level in Level}
    for checkpoint, share in zip(checkpoints, shares):
        by_level[checkpoint["level"]] += share
    weighted = sum(level * miles for level, miles in by_level.items())
    return {
        "distance_miles": round(total_miles, 1),
        "duration_hours": round(duration_hours, 2),
        "no_travel_miles": round(by_level[Level.NO_TRAVEL], 1),
        "severe_miles": round(by_level[Level.SEVERE], 1),
        "high_miles": round(by_level[Level.HIGH], 1),
        "moderate_miles": round(by_level[Level.MODERATE], 1),
        "low_miles": round(by_level[Level.LOW], 1),
        "avg_risk": round(weighted / total_miles, 3) if total_miles else 0.0,
        "max_level": max(c["level"] for c in checkpoints),
    }


# Order of preference. "No Travel" is not in the brief's list but is worse than Severe, so it goes first.
CRITERIA = (
    ("no_travel_miles", "No Travel miles"),
    ("severe_miles", "Severe miles"),
    ("high_miles", "High miles"),
    ("avg_risk", "average risk"),
    ("duration_hours", "travel time"),
)


def _key(route: dict) -> tuple:
    return tuple(route["summary"][field] for field, _ in CRITERIA)


def rank(routes: list[dict]) -> list[dict]:
    return sorted(routes, key=_key)


def _duration(hours: float) -> str:
    h, m = divmod(round(hours * 60), 60)
    return f"{h}h {m:02d}m" if h else f"{m} min"


def explain(ranked: list[dict]) -> str:
    name, best = ranked[0]["id"], ranked[0]["summary"]
    if best["no_travel_miles"]:
        return f"Do not leave yet. Every route hits No Travel weather; {name} has the least of it."
    if len(ranked) == 1:
        return f"Route {name} is the only route for this trip."
    other, next_best = ranked[1]["id"], ranked[1]["summary"]
    for field, label in CRITERIA:
        difference = next_best[field] - best[field]
        if not difference:
            continue
        if field == "duration_hours":
            return f"Take {name}. Weather risk matches {other}, and it is {_duration(difference)} quicker."
        if field == "avg_risk":
            return f"Take {name}. Its average weather risk is lower than on {other}."
        return f"Take {name}. It has {difference:.0f} fewer {label} than {other}."
    return f"{name} and {other} are equal on risk and time."
