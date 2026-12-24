from django.test import SimpleTestCase

from planner.services.routing import backtracks, cut_points, join


def line(start_mile, end_mile):
    miles = [start_mile + i * 0.5 for i in range(int((end_mile - start_mile) * 2) + 1)]
    return {"points": [(40.0, -100 + m / 53) for m in miles], "miles": miles, "seconds": [m * 60 for m in miles]}


class JoinTests(SimpleTestCase):
    def test_distance_and_time_keep_accumulating(self):
        joined = join([line(0, 10), line(0, 5)])
        self.assertEqual((joined["miles"][-1], joined["seconds"][-1]), (15, 900))
        self.assertEqual(len(joined["points"]), len(joined["miles"]))


class CutPointTests(SimpleTestCase):
    def test_long_guide_is_cut_into_even_pieces_heading_east(self):
        cuts = cut_points(line(0, 1200))
        self.assertEqual(len(cuts), 2)
        self.assertEqual(cuts[0]["heading"], 90)


class BacktrackTests(SimpleTestCase):
    def test_short_spur_on_a_long_route_is_detected(self):
        main, spur = line(0, 1000), line(0, 15)
        there = [(40.0 + m / 69, -100 + 500 / 53) for m in spur["miles"]]
        points = main["points"][:1001] + there + there[::-1] + main["points"][1001:]
        miles = [i * 0.5 for i in range(len(points))]
        self.assertTrue(backtracks({"points": points, "miles": miles}))

    def test_out_and_back_spur_is_detected(self):
        out = line(0, 40)
        spur = join([out, {"points": out["points"][::-1], "miles": out["miles"], "seconds": out["seconds"]}])
        self.assertTrue(backtracks(spur))
        self.assertFalse(backtracks(out))
