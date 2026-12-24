"""Hourly forecasts from Open-Meteo, fetched in batches and shared between nearby points."""

import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.core.cache import cache

from .errors import PlanError
from .http import get_json

FIELDS = ("wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall", "temperature_2m")
BATCH = 100
FORECAST_DAYS = 15
CELL_DEGREES = 0.1  # about 7 miles, close to the forecast model's own resolution


class Pacer:
    """Keeps under the free tier's limit, which counts every location in a request, per minute."""

    def __init__(self, limit: int = 550, window: float = 60.0, clock=time.monotonic, sleep=time.sleep):
        self.limit, self.window, self.clock, self.sleep = limit, window, clock, sleep
        self.sent: deque[tuple[float, int]] = deque()
        self.lock = threading.Lock()

    def wait(self, locations: int) -> None:
        with self.lock:
            while True:
                now = self.clock()
                while self.sent and now - self.sent[0][0] >= self.window:
                    self.sent.popleft()
                if not self.sent or sum(n for _, n in self.sent) + locations <= self.limit:
                    break
                self.sleep(self.window - (now - self.sent[0][0]))
            self.sent.append((self.clock(), locations))


PACER = Pacer()


def cell(point: tuple[float, float]) -> tuple[float, float]:
    return (round(point[0] / CELL_DEGREES) * CELL_DEGREES, round(point[1] / CELL_DEGREES) * CELL_DEGREES)


def _hour_key(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:00")


def fetch(points: list[tuple[float, float]], start: datetime, end: datetime) -> dict:
    """Return {cell: {hour: {field: value}}} covering start..end."""
    start_hour, end_hour = _hour_key(start), _hour_key(end + timedelta(hours=1))
    result, missing = {}, []
    for c in dict.fromkeys(cell(p) for p in points):
        key = f"wx:{c[0]:.1f},{c[1]:.1f}:{start_hour}:{end_hour}"
        if (hit := cache.get(key)) is not None:
            result[c] = hit
        else:
            missing.append((c, key))
    for i in range(0, len(missing), BATCH):
        batch = missing[i : i + BATCH]
        PACER.wait(len(batch))
        data = get_json("GET", settings.OPEN_METEO_URL, "weather", params={
            "latitude": ",".join(f"{c[0]:.1f}" for c, _ in batch),
            "longitude": ",".join(f"{c[1]:.1f}" for c, _ in batch),
            "hourly": ",".join(FIELDS),
            "start_hour": start_hour,
            "end_hour": end_hour,
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "timezone": "GMT",
        })
        for (c, key), location in zip(batch, data if isinstance(data, list) else [data]):
            hourly = location["hourly"]
            series = {t: {f: hourly[f][n] for f in FIELDS} for n, t in enumerate(hourly["time"])}
            cache.set(key, series, 900)
            result[c] = series
    return result


def at(forecast: dict, point: tuple[float, float], moment: datetime) -> dict:
    """Conditions at one place and time.

    Open-Meteo's rain and snow values are totals for the hour ENDING at the timestamp, so they come from the next
    hour mark. Wind and temperature are instantaneous and come from the nearest one.
    """
    series = forecast[cell(point)]
    floor = moment.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    nearest = series.get(_hour_key(floor + timedelta(hours=moment.minute >= 30)))
    ending = series.get(_hour_key(floor + timedelta(hours=1)))
    if not nearest or not ending or nearest["wind_speed_10m"] is None or ending["rain"] is None:
        raise PlanError("The forecast does not reach that far ahead. Pick an earlier departure.")
    return {
        "wind_mph": nearest["wind_speed_10m"],
        "gust_mph": nearest["wind_gusts_10m"] or 0.0,
        "temp_f": nearest["temperature_2m"],
        "rain_iph": round((ending["rain"] or 0.0) + (ending["showers"] or 0.0), 3),
        "snow_iph": round(ending["snowfall"] or 0.0, 3),
    }
