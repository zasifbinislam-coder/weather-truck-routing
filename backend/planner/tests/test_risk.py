from django.test import SimpleTestCase

from planner.services.risk import Level, classify, rain_level, snow_level, wind_level


class WindTests(SimpleTestCase):
    def test_band_edges_for_a_light_load(self):
        cases = [(24.9, Level.LOW), (25, Level.MODERATE), (34.9, Level.MODERATE), (35, Level.HIGH),
                 (44.9, Level.HIGH), (45, Level.SEVERE), (54.9, Level.SEVERE), (55, Level.NO_TRAVEL)]
        for mph, expected in cases:
            with self.subTest(mph=mph):
                self.assertEqual(wind_level(mph, 10_000), expected)

    def test_load_rules_apply_only_above_the_weight(self):
        self.assertEqual(wind_level(45, 30_000), Level.SEVERE)
        self.assertEqual(wind_level(45, 30_001), Level.NO_TRAVEL)
        self.assertEqual(wind_level(35, 40_000), Level.HIGH)
        self.assertEqual(wind_level(35, 40_001), Level.SEVERE)
        self.assertEqual(wind_level(55, 0), Level.NO_TRAVEL)


class PrecipitationTests(SimpleTestCase):
    def test_rain_edges(self):
        cases = [(0.09, Level.LOW), (0.10, Level.MODERATE), (0.25, Level.HIGH), (0.50, Level.SEVERE),
                 (1.00, Level.SEVERE), (1.01, Level.NO_TRAVEL)]
        for rate, expected in cases:
            with self.subTest(rate=rate):
                self.assertEqual(rain_level(rate), expected)

    def test_snow_edges(self):
        cases = [(0.49, Level.LOW), (0.5, Level.MODERATE), (1.0, Level.HIGH), (2.0, Level.SEVERE),
                 (3.0, Level.SEVERE), (3.01, Level.NO_TRAVEL)]
        for rate, expected in cases:
            with self.subTest(rate=rate):
                self.assertEqual(snow_level(rate), expected)


class ClassifyTests(SimpleTestCase):
    def test_worst_condition_wins_and_is_named(self):
        level, reasons = classify(wind_mph=30, rain_iph=0.6, snow_iph=0, load_lb=20_000)
        self.assertEqual(level, Level.SEVERE)
        self.assertEqual(reasons, ["rain"])
