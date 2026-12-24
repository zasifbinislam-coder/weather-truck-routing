"""Place search using Photon (OpenStreetMap data)."""

from django.core.cache import cache

from .errors import PlanError
from .http import get_json


def search(query: str, limit: int = 5) -> list[dict]:
    key = f"geo:{limit}:{query.strip().lower()}".replace(" ", "_")
    if (hit := cache.get(key)) is not None:
        return hit
    data = get_json("GET", "https://photon.komoot.io/api/", "geocoding", params={"q": query, "limit": limit})
    results = []
    for feature in data.get("features", []):
        props = feature["properties"]
        parts = [props.get(k) for k in ("name", "city", "state", "country")]
        lon, lat = feature["geometry"]["coordinates"]
        results.append({"label": ", ".join(dict.fromkeys(p for p in parts if p)), "lat": lat, "lon": lon})
    cache.set(key, results, 86400)
    return results


def resolve(value) -> dict:
    """Accept a picked suggestion ({label, lat, lon}) or free text."""
    if isinstance(value, dict) and "lat" in value and "lon" in value:
        try:
            lat, lon = float(value["lat"]), float(value["lon"])
        except (TypeError, ValueError) as exc:
            raise PlanError("Coordinates must be numbers.") from exc
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise PlanError("Coordinates are out of range.")
        return {"label": str(value.get("label", f"{lat}, {lon}"))[:200], "lat": lat, "lon": lon}
    if not isinstance(value, str) or not value.strip():
        raise PlanError("Enter both an origin and a destination.")
    matches = search(value[:200], 1)
    if not matches:
        raise PlanError(f"No place found for '{value[:80]}'.")
    return matches[0]
