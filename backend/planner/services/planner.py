"""Turn a validated request into ranked routes and a corridor forecast."""

from datetime import datetime, timedelta, timezone

from . import geocoding, routing, weather
from .errors import PlanError
from .geo import haversine, offset
from .recommend import explain, rank, summarize
from .risk import classify

INTERVALS = (10, 25, 50)
MAX_DIRECT_MILES = 2800
SLIDER_HOURS = 48


def parse_request(body: dict) -> dict:
    try:
        departure = datetime.fromisoformat(str(body["departure"]).replace("Z", "+00:00"))
        load = float(body["load_weight_lb"])
        interval = int(body.get("interval_miles", 25))
    except (KeyError, TypeError, ValueError) as exc:
        raise PlanError("Provide a departure time and a load weight.") from exc
    if departure.tzinfo is None:
        raise PlanError("Departure time needs a timezone offset.")
    now = datetime.now(timezone.utc)
    if departure < now - timedelta(hours=1):
        raise PlanError("Departure time is in the past.")
    if departure > now + timedelta(days=weather.FORECAST_DAYS - 3):
        raise PlanError("Departure is beyond the forecast range. Choose a date within 12 days.")
    if not 0 <= load <= 200_000:
        raise PlanError("Load weight must be between 0 and 200,000 lb.")
    if interval not in INTERVALS:
        raise PlanError("Sampling interval must be 10, 25 or 50 miles.")
    return {"departure": departure.astimezone(timezone.utc), "load": load, "interval": interval}


def sample(route: dict, interval: float) -> list[dict]:
    """Checkpoints every `interval` miles, plus the destination."""
    points, miles, seconds = route["points"], route["miles"], route["seconds"]
    total = miles[-1]
    targets = [i * interval for i in range(int(total // interval) + 1)]
    if total - targets[-1] > 1:
        targets.append(total)
    result, i = [], 1
    for target in targets:
        while i < len(miles) - 1 and miles[i] < target:
            i += 1
        span = miles[i] - miles[i - 1]
        f = min(1.0, max(0.0, (target - miles[i - 1]) / span)) if span else 0.0
        (lat1, lon1), (lat2, lon2) = points[i - 1], points[i]
        result.append({
            "mile": target,
            "lat": lat1 + (lat2 - lat1) * f,
            "lon": lon1 + (lon2 - lon1) * f,
            "seconds": seconds[i - 1] + (seconds[i] - seconds[i - 1]) * f,
        })
    return result


def corridor_points(routes: list[dict]) -> list[tuple[float, float]]:
    """A band of grid points along and beside every route, without near-duplicates."""
    longest = max(r["miles"][-1] for r in routes)
    spacing = max(40.0, longest / 24)
    picked: list[tuple[float, float]] = []
    for route in routes:
        for c in sample(route, spacing):
            for north, east in ((0, 0), (spacing, 0), (-spacing, 0), (0, spacing), (0, -spacing)):
                point = offset((c["lat"], c["lon"]), north, east)
                if all(haversine(point, other) > spacing * 0.75 for other in picked):
                    picked.append(point)
    return picked


def thin(points: list[tuple[float, float]], limit: int = 700) -> list[list[float]]:
    step = max(1, len(points) // limit)
    kept = points[::step]
    if kept[-1] != points[-1]:
        kept.append(points[-1])
    return [[round(a, 5), round(b, 5)] for a, b in kept]


def build_plan(body: dict) -> dict:
    params = parse_request(body)
    origin, destination = geocoding.resolve(body.get("origin")), geocoding.resolve(body.get("destination"))
    direct = haversine((origin["lat"], origin["lon"]), (destination["lat"], destination["lon"]))
    if direct < 5:
        raise PlanError("Origin and destination are too close together.")
    if direct > MAX_DIRECT_MILES:
        raise PlanError(f"Trips are limited to {MAX_DIRECT_MILES} miles in a straight line.")

    departure, load = params["departure"], params["load"]
    raw = routing.get_routes(origin, destination)
    sampled = [sample(r, params["interval"]) for r in raw]

    supplied = body.get("weather")
    if supplied is not None and not isinstance(supplied, dict):
        raise PlanError("The weather data was not in the expected format.")
    longest = max(r["seconds"][-1] for r in raw)
    heat_start = departure.replace(minute=0, second=0, microsecond=0)
    heat_points = corridor_points(raw)
    needed: list[dict] = []

    def forecast_for(points, start, end):
        try:
            return weather.fetch(points, start, end, supplied)
        except weather.WeatherNeeded as exc:
            needed.extend(exc.requests)  # collect both sets so the browser fetches everything in one go

    checkpoint_forecast = forecast_for(
        [(c["lat"], c["lon"]) for cps in sampled for c in cps], departure, departure + timedelta(seconds=longest)
    )
    heat_forecast = forecast_for(heat_points, heat_start, heat_start + timedelta(hours=SLIDER_HOURS))
    if needed:
        raise weather.WeatherNeeded(needed)

    routes = []
    for number, (route, checkpoints) in enumerate(zip(raw, sampled)):
        for c in checkpoints:
            eta = departure + timedelta(seconds=c.pop("seconds"))
            conditions = weather.at(checkpoint_forecast, (c["lat"], c["lon"]), eta)
            level, reasons = classify(conditions["wind_mph"], conditions["rain_iph"], conditions["snow_iph"], load)
            c.update(conditions, eta=eta.isoformat(), level=level, reasons=reasons,
                     mile=round(c["mile"], 1), lat=round(c["lat"], 5), lon=round(c["lon"], 5))
        duration = route["seconds"][-1] / 3600
        routes.append({
            "id": "ABC"[number],
            "geometry": thin(route["points"]),
            "checkpoints": checkpoints,
            "arrival": (departure + timedelta(hours=duration)).isoformat(),
            "summary": summarize(checkpoints, route["miles"][-1], duration),
        })

    ranked = rank(routes)
    return {
        "origin": origin,
        "destination": destination,
        "departure": departure.isoformat(),
        "load_weight_lb": load,
        "routes": ranked,
        "recommended_id": ranked[0]["id"],
        "explanation": explain(ranked),
        "heatmap": build_heatmap(raw, heat_points, heat_forecast, heat_start, load),
    }


def build_heatmap(routes: list[dict], points: list, forecast: dict, start: datetime, load: float) -> dict:
    """Every slider hour for every corridor point, so the browser never has to refetch."""
    cells = []
    for point in points:
        frames = []
        for hour in range(SLIDER_HOURS + 1):
            c = weather.at(forecast, point, start + timedelta(hours=hour))
            level, _ = classify(c["wind_mph"], c["rain_iph"], c["snow_iph"], load)
            frames.append([int(level), round(c["wind_mph"]), c["rain_iph"], c["snow_iph"]])
        cells.append({"lat": round(point[0], 3), "lon": round(point[1], 3), "frames": frames})
    radius = max(40.0, max(r["miles"][-1] for r in routes) / 24)
    return {"start": start.isoformat(), "hours": SLIDER_HOURS, "radius_miles": round(radius, 1), "cells": cells}
