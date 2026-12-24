from django.test import SimpleTestCase

from planner.services.recommend import explain, rank, summarize
from planner.services.risk import Level


def route(name, hours, **miles):
    summary = {"no_travel_miles": 0, "severe_miles": 0, "high_miles": 0, "avg_risk": 0.0,
               "duration_hours": hours, **miles}
    return {"id": name, "summary": summary}


class RankTests(SimpleTestCase):
    def order(self, *routes):
        return [r["id"] for r in rank(list(routes))]

    def test_priorities_are_applied_in_order(self):
        self.assertEqual(self.order(route("a", 1, severe_miles=5), route("b", 9, high_miles=500)), ["b", "a"])
        self.assertEqual(self.order(route("a", 1, high_miles=5), route("b", 9, avg_risk=1.0)), ["b", "a"])
        self.assertEqual(self.order(route("a", 1, avg_risk=0.5), route("b", 9, avg_risk=0.1)), ["b", "a"])
        self.assertEqual(self.order(route("a", 9), route("b", 8)), ["b", "a"])

    def test_no_travel_outranks_severe(self):
        self.assertEqual(self.order(route("a", 1, no_travel_miles=1), route("b", 9, severe_miles=400)), ["b", "a"])


class ExplainTests(SimpleTestCase):
    def test_time_decides_when_weather_is_equal(self):
        text = explain([route("A", 15.5), route("B", 17)])
        self.assertEqual(text, "Take A. Weather risk matches B, and it is 1h 30m quicker.")


class SummarizeTests(SimpleTestCase):
    def test_miles_are_weighted_by_what_each_checkpoint_covers(self):
        checkpoints = [{"mile": 0, "level": Level.LOW}, {"mile": 25, "level": Level.SEVERE},
                       {"mile": 50, "level": Level.LOW}, {"mile": 60, "level": Level.HIGH}]
        s = summarize(checkpoints, total_miles=60, duration_hours=1.2)
        self.assertEqual(s["severe_miles"], 25.0)
        self.assertEqual(s["high_miles"], 5.0)
        self.assertEqual(s["avg_risk"], round((25 * 3 + 5 * 2) / 60, 3))
        self.assertEqual(s["max_level"], Level.SEVERE)
