import math

EARTH_MILES = 3958.8


def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance in miles between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_MILES * math.asin(math.sqrt(h))


def offset(point: tuple[float, float], north_miles: float, east_miles: float) -> tuple[float, float]:
    lat, lon = point
    return (lat + north_miles / 69.0, lon + east_miles / (69.172 * math.cos(math.radians(lat))))
