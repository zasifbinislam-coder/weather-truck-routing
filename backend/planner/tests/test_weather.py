from datetime import datetime, timezone

from django.test import SimpleTestCase

from planner.services.weather import Pacer, at, cell


class PacerTests(SimpleTestCase):
    def test_waits_only_when_the_minute_budget_is_spent(self):
        now, waits = [0.0], []

        def sleep(seconds):
            waits.append(seconds)
            now[0] += seconds

        pacer = Pacer(limit=200, clock=lambda: now[0], sleep=sleep)
        pacer.wait(100)
        pacer.wait(100)
        self.assertEqual(waits, [])
        pacer.wait(100)
        self.assertEqual(waits, [60.0])


class ForecastLookupTests(SimpleTestCase):
    def test_rain_comes_from_the_hour_ending_after_arrival(self):
        def values(wind, rain):
            return {"wind_speed_10m": wind, "wind_gusts_10m": 0, "rain": rain, "showers": 0, "snowfall": 0,
                    "temperature_2m": 50}

        point = (40.0, -100.0)
        forecast = {cell(point): {"2026-01-01T10:00": values(10, 0.0), "2026-01-01T11:00": values(30, 0.4)}}
        conditions = at(forecast, point, datetime(2026, 1, 1, 10, 20, tzinfo=timezone.utc))
        self.assertEqual((conditions["wind_mph"], conditions["rain_iph"]), (10, 0.4))
