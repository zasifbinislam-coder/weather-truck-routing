"""Truck routes from Valhalla, topped up to three when the API offers fewer alternatives."""

import math
import threading
import time

from django.conf import settings
from django.core.cache import cache

from .errors import PlanError
from .geo import haversine, offset
from .http import get_json

ROUTE_COUNT = 3
# The public truck router rejects requests longer than 1500 km, measured straight between the locations.
MAX_REQUEST_MILES = 870
PIECE_MILES = 500
_lock = threading.Lock()
_last_call = 0.0


def decode_polyline(encoded: str, precision: int = 6) -> list[tuple[float, float]]:
    points, index, lat, lon, factor = [], 0, 0, 0, 10**precision
    while index < len(encoded):
        deltas = []
        for _ in range(2):
            shift = result = 0
            while True:
                byte = ord(encoded[index]) - 63
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            deltas.append(~(result >> 1) if result & 1 else result >> 1)
        lat += deltas[0]
        lon += deltas[1]
        points.append((lat / factor, lon / factor))
    return points


def parse_trip(trip: dict) -> dict:
    """Flatten a Valhalla trip into points with cumulative miles and seconds, using per-manoeuvre speeds."""
    points, miles, seconds = [], [], []
    for leg in trip["legs"]:
        shape = decode_polyline(leg["shape"])
        base = len(points)
        for i, point in enumerate(shape):
            step = haversine(shape[i - 1], point) if i else 0.0
            miles.append((miles[-1] if miles else 0.0) + step)
            points.append(point)
        seconds.extend([None] * len(shape))
        elapsed = seconds[base - 1] if base else 0.0
        for move in leg["maneuvers"]:
            start, end = base + move["begin_shape_index"], base + move["end_shape_index"]
            span = miles[end] - miles[start]
            for i in range(start, end + 1):
                fraction = (miles[i] - miles[start]) / span if span else 0.0
                seconds[i] = elapsed + move["time"] * fraction
            elapsed += move["time"]
        for i in range(base, len(points)):
            if seconds[i] is None:
                seconds[i] = seconds[i - 1] if i else 0.0
    return {"points": points, "miles": miles, "seconds": seconds}


def _call(locations: list[dict], alternates: int) -> list[dict]:
    """One truck routing request."""
    global _last_call
    payload = {"locations": locations, "costing": "truck", "units": "miles", "alternates": alternates}
    with _lock:  # the public server asks for at most one request per second
        time.sleep(max(0.0, 1.0 - (time.monotonic() - _last_call)))
        try:
            data = get_json("POST", f"{settings.VALHALLA_URL}/route", "routing", json=payload)
        finally:
            _last_call = time.monotonic()
    return [parse_trip(item["trip"]) for item in [data, *data.get("alternates", [])]]


def straight_miles(locations: list[dict]) -> float:
    return sum(haversine((a["lat"], a["lon"]), (b["lat"], b["lon"])) for a, b in zip(locations, locations[1:]))


def _guides(locations: list[dict]) -> list[dict]:
    """Car routes from OSRM, used only to choose where to cut a long trip into pieces."""
    coords = ";".join(f"{p['lon']:.5f},{p['lat']:.5f}" for p in locations)
    alternatives = "true" if len(locations) == 2 else "false"
    data = get_json("GET", f"{settings.OSRM_URL}/route/v1/driving/{coords}", "routing",
                    params={"overview": "full", "geometries": "polyline6", "alternatives": alternatives})
    guides = []
    for route in data["routes"]:
        points = decode_polyline(route["geometry"])
        miles = [0.0]
        for a, b in zip(points, points[1:]):
            miles.append(miles[-1] + haversine(a, b))
        guides.append({"points": points, "miles": miles})
    return guides


def cut_points(guide: dict) -> list[dict]:
    """Stops spaced along a guide route, with the direction of travel so they snap to the right carriageway."""
    points, miles = guide["points"], guide["miles"]
    pieces = math.ceil(miles[-1] / PIECE_MILES)
    cuts, i = [], 0
    for n in range(1, pieces):
        while miles[i] < miles[-1] * n / pieces:
            i += 1
        ahead = next((j for j in range(i + 1, len(points)) if miles[j] - miles[i] > 0.1), len(points) - 1)
        (lat1, lon1), (lat2, lon2) = points[i], points[ahead]
        heading = math.degrees(math.atan2((lon2 - lon1) * math.cos(math.radians(lat1)), lat2 - lat1)) % 360
        cuts.append({"lat": lat1, "lon": lon1, "heading": round(heading), "heading_tolerance": 60})
    return cuts


def join(pieces: list[dict]) -> dict:
    points, miles, seconds = [], [], []
    for piece in pieces:
        base_miles, base_seconds = (miles[-1], seconds[-1]) if miles else (0.0, 0.0)
        points += piece["points"]
        miles += [base_miles + m for m in piece["miles"]]
        seconds += [base_seconds + t for t in piece["seconds"]]
    return {"points": points, "miles": miles, "seconds": seconds}


def _pieced(ends: list[dict], guide: dict) -> dict:
    stops = [ends[0], *cut_points(guide), ends[-1]]
    return join([_call([a, b], 0)[0] for a, b in zip(stops, stops[1:])])


def _truck_route(locations: list[dict]) -> dict:
    """A truck route through the locations, whatever its length."""
    if straight_miles(locations) <= MAX_REQUEST_MILES:
        return _call(locations, 0)[0]
    return _pieced(locations, _guides(locations)[0])


def _alternatives(ends: list[dict]) -> list[dict]:
    if straight_miles(ends) <= MAX_REQUEST_MILES:
        return _call(ends, ROUTE_COUNT - 1)
    return [_pieced(ends, guide) for guide in _guides(ends)[:ROUTE_COUNT]]


def _every(route: dict, spacing: float) -> list[tuple[float, float]]:
    picked, target = [], 0.0
    for point, mile in zip(route["points"], route["miles"]):
        if mile >= target:
            picked.append(point)
            target = mile + spacing
    return picked


def overlap(candidate: dict, other: dict) -> float:
    """Share of the candidate that runs within 4 miles of the other route."""
    spacing = max(2.0, candidate["miles"][-1] / 80)
    others = _every(other, 2.0)
    samples = _every(candidate, spacing)
    near = sum(any(abs(s[0] - o[0]) < 0.06 and haversine(s, o) < 4 for o in others) for s in samples)
    return near / len(samples)


def backtracks(route: dict) -> bool:
    """Detect out-and-back spurs: coming back beside a spot passed several miles earlier."""
    step = 0.5
    seen: dict[tuple[int, int], float] = {}
    repeated = 0.0
    for n, (lat, lon) in enumerate(_every(route, step)):
        travelled = n * step
        row, column = round(lat * 200), round(lon * 200)  # cells of about a third of a mile
        nearby = (seen.get((row + i, column + j)) for i in (-1, 0, 1) for j in (-1, 0, 1))
        if any(mile is not None and travelled - mile > 3 for mile in nearby):
            repeated += step
        seen.setdefault((row, column), travelled)
    return repeated > 5


def _via_points(origin: dict, destination: dict, primary: dict):
    """Points pushed sideways from the primary route, nearest detours first."""
    a, b = (origin["lat"], origin["lon"]), (destination["lat"], destination["lon"])
    direct = haversine(a, b)
    north = (b[0] - a[0]) * 69.0
    east = (b[1] - a[1]) * 69.172 * math.cos(math.radians((a[0] + b[0]) / 2))
    length = math.hypot(north, east) or 1.0
    normal = (-east / length, north / length)
    middle = next(p for p, m in zip(primary["points"], primary["miles"]) if m >= primary["miles"][-1] / 2)
    for fraction in (0.12, -0.12, 0.22, -0.22, 0.35, -0.35):
        distance = direct * fraction
        yield offset(middle, normal[0] * distance, normal[1] * distance)


def _acceptable(candidate: dict, routes: list[dict]) -> bool:
    if candidate["seconds"][-1] > routes[0]["seconds"][-1] * 1.6:
        return False
    return not backtracks(candidate) and all(overlap(candidate, r) < 0.85 for r in routes)


def get_routes(origin: dict, destination: dict) -> list[dict]:
    key = "route:" + ":".join(f"{p['lat']:.4f},{p['lon']:.4f}" for p in (origin, destination))
    if (hit := cache.get(key)) is not None:
        return hit
    ends = [{"lat": p["lat"], "lon": p["lon"]} for p in (origin, destination)]
    try:
        found = _alternatives(ends)
    except PlanError as exc:
        if exc.status == 502:
            raise PlanError("No truck route found. Check both places are reachable by road.", 502) from exc
        raise
    routes = [found[0]]
    for candidate in found[1:]:
        if len(routes) < ROUTE_COUNT and overlap(candidate, routes[0]) < 0.95:
            routes.append(candidate)
    for lat, lon in _via_points(origin, destination, routes[0]):
        if len(routes) >= ROUTE_COUNT:
            break
        via = {"lat": lat, "lon": lon, "type": "through", "radius": 20000}
        try:
            candidate = _truck_route([ends[0], via, ends[1]])
        except PlanError:
            continue  # the offset point can land somewhere with no road
        if _acceptable(candidate, routes):
            routes.append(candidate)
    cache.set(key, routes, 3600)
    return routes
