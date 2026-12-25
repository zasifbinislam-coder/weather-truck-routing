from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase

from planner.services import geocoding
from planner.services.errors import PlanError


class BackupTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_next_provider_answers_when_one_is_unreachable(self):
        def fake(method, url, service, **kwargs):
            if "open-meteo" not in url:
                raise PlanError("unreachable", 502)
            return {"results": [
                {"name": "Denver", "admin1": "Iowa", "latitude": 42.2, "longitude": -92.3},
                {"name": "Denver", "admin1": "Colorado", "latitude": 39.7, "longitude": -105.0},
            ]}

        with mock.patch.object(geocoding, "get_json", fake):
            self.assertEqual(geocoding.resolve("Denver, CO")["lat"], 39.7)
