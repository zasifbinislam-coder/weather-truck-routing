"""Place search on OpenStreetMap data, with backups because free services sometimes refuse cloud servers."""

import logging

from django.core.cache import cache

from .errors import PlanError
from .http import get_json

logger = logging.getLogger(__name__)

US_STATES = dict(pair.split(":") for pair in (
    "al:alabama,ak:alaska,az:arizona,ar:arkansas,ca:california,co:colorado,ct:connecticut,de:delaware,"
    "dc:district of columbia,fl:florida,ga:georgia,hi:hawaii,id:idaho,il:illinois,in:indiana,ia:iowa,ks:kansas,"
    "ky:kentucky,la:louisiana,me:maine,md:maryland,ma:massachusetts,mi:michigan,mn:minnesota,ms:mississippi,"
    "mo:missouri,mt:montana,ne:nebraska,nv:nevada,nh:new hampshire,nj:new jersey,nm:new mexico,ny:new york,"
    "nc:north carolina,nd:north dakota,oh:ohio,ok:oklahoma,or:oregon,pa:pennsylvania,ri:rhode island,"
    "sc:south carolina,sd:south dakota,tn:tennessee,tx:texas,ut:utah,vt:vermont,va:virginia,wa:washington,"
    "wv:west virginia,wi:wisconsin,wy:wyoming"
).split(","))


def _place(parts, lat, lon) -> dict:
    return {"label": ", ".join(dict.fromkeys(p for p in parts if p)), "lat": float(lat), "lon": float(lon)}


def photon(query: str, limit: int) -> list[dict]:
    data = get_json("GET", "https://photon.komoot.io/api/", "geocoding", params={"q": query, "limit": limit})
    results = []
    for feature in data.get("features", []):
        props = feature["properties"]
        lon, lat = feature["geometry"]["coordinates"]
        results.append(_place([props.get(k) for k in ("name", "city", "state", "country")], lat, lon))
    return results


def nominatim(query: str, limit: int) -> list[dict]:
    """Only for submitted searches: its usage policy does not allow search-as-you-type."""
    data = get_json("GET", "https://nominatim.openstreetmap.org/search", "geocoding",
                    params={"q": query, "limit": limit, "format": "jsonv2"})
    return [_place([item["display_name"]], item["lat"], item["lon"]) for item in data]


def open_meteo(query: str, limit: int) -> list[dict]:
    """Knows towns and cities only, searched by name; "City, ST" is narrowed down here."""
    name, _, region = (part.strip() for part in query.partition(","))
    wanted = US_STATES.get(region.lower(), region.lower())
    data = get_json("GET", "https://geocoding-api.open-meteo.com/v1/search", "geocoding",
                    params={"name": name, "count": 20})
    results = []
    for item in data.get("results", []):
        regions = [str(item.get(k, "")).lower() for k in ("admin1", "country", "country_code")]
        if not wanted or any(r.startswith(wanted) for r in regions):
            parts = [item.get(k) for k in ("name", "admin1", "country")]
            results.append(_place(parts, item["latitude"], item["longitude"]))
    return results[:limit]


def _cached(kind: str, providers, query: str, limit: int) -> list[dict]:
    """Ask each provider in turn until one can be reached."""
    key = f"geo:{kind}:{query.strip().lower()}".replace(" ", "_")
    if (hit := cache.get(key)) is not None:
        return hit
    failure = PlanError("Could not reach the geocoding service. Try again.", 502)
    for provider in providers:
        try:
            results = provider(query, limit)
        except PlanError as exc:
            logger.warning("Geocoder %s failed: %s", provider.__name__, exc)
            failure = exc
            continue
        cache.set(key, results, 86400)
        return results
    raise failure


def search(query: str, limit: int = 5) -> list[dict]:
    """Suggestions while the user types."""
    return _cached("suggest", (photon, open_meteo), query, limit)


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
    matches = _cached("find", (photon, nominatim, open_meteo), value[:200], 1)
    if not matches:
        raise PlanError(f"No place found for '{value[:80]}'.")
    return matches[0]
