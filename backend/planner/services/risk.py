"""Risk rules from the assessment brief. Bands are half-open: a value on a lower edge belongs to the higher band."""

from enum import IntEnum


class Level(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


def wind_level(mph: float, load_lb: float) -> Level:
    if mph >= 55:
        return Level.NO_TRAVEL
    if mph >= 45:
        return Level.NO_TRAVEL if load_lb > 30_000 else Level.SEVERE
    if mph >= 35:
        return Level.SEVERE if load_lb > 40_000 else Level.HIGH
    if mph >= 25:
        return Level.MODERATE
    return Level.LOW


def _precipitation_level(rate: float, moderate: float, high: float, severe: float, severe_max: float) -> Level:
    if rate > severe_max:
        return Level.NO_TRAVEL
    if rate >= severe:
        return Level.SEVERE
    if rate >= high:
        return Level.HIGH
    if rate >= moderate:
        return Level.MODERATE
    return Level.LOW


def rain_level(inches_per_hour: float) -> Level:
    return _precipitation_level(inches_per_hour, 0.10, 0.25, 0.50, 1.00)


def snow_level(inches_per_hour: float) -> Level:
    return _precipitation_level(inches_per_hour, 0.5, 1.0, 2.0, 3.0)


def classify(wind_mph: float, rain_iph: float, snow_iph: float, load_lb: float) -> tuple[Level, list[str]]:
    """Return the worst level across conditions and the conditions that caused it."""
    levels = {"wind": wind_level(wind_mph, load_lb), "rain": rain_level(rain_iph), "snow": snow_level(snow_iph)}
    worst = max(levels.values())
    reasons = [name for name, level in levels.items() if level == worst] if worst > Level.LOW else []
    return worst, reasons
