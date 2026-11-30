import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("enroll", ROOT / "settings" / "enroll.py")
enroll = importlib.util.module_from_spec(spec)
spec.loader.exec_module(enroll)


def point(*values):
    return [float(v) for v in values]


class PickDiverse(unittest.TestCase):
    def test_keeps_far_apart_views(self):
        views = [point(0, 0), point(0, 0.001), point(1, 0), point(0, 1), point(1, 1)]
        chosen = enroll.pick_diverse(views, count=4, spread=0.05)
        self.assertEqual(len(chosen), 4)
        twins = [view for view in chosen if view in (point(0, 0), point(0, 0.001))]
        self.assertEqual(len(twins), 1)

    def test_stops_at_count(self):
        views = [point(i, 0) for i in range(20)]
        self.assertEqual(len(enroll.pick_diverse(views, count=8, spread=0.05)), 8)

    def test_drops_near_duplicates(self):
        views = [point(0, 0)] * 10 + [point(0, 0.01)]
        self.assertEqual(enroll.pick_diverse(views, count=8, spread=0.05), [point(0, 0)])

    def test_first_view_is_the_median_one(self):
        views = [point(0, 0), point(1, 0), point(2, 0)]
        self.assertEqual(enroll.pick_diverse(views, count=1, spread=0.05), [point(1, 0)])


if __name__ == "__main__":
    unittest.main()
