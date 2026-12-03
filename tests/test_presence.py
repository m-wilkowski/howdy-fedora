import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("presence", ROOT / "settings" / "presence.py")
presence = importlib.util.module_from_spec(spec)
spec.loader.exec_module(presence)


def run(looks):
    tracker = presence.Tracker()
    return [tracker.look(present) for present in looks], tracker


class Decisions(unittest.TestCase):
    def test_warns_after_two_misses_in_a_row(self):
        actions, _ = run([True, False, False])
        self.assertEqual(actions, [None, None, "warn"])

    def test_one_miss_is_not_enough(self):
        actions, _ = run([False, True, False, True])
        self.assertEqual(actions, [None, None, None, None])

    def test_warns_once_while_still_away(self):
        actions, _ = run([False, False, False, False])
        self.assertEqual(actions.count("warn"), 1)

    def test_face_back_cancels_the_warning(self):
        actions, tracker = run([False, False, True])
        self.assertEqual(actions[-1], "cancel")
        self.assertFalse(tracker.warning)

    def test_covered_camera_cancels_and_never_warns(self):
        actions, _ = run([False, False, None, None, None])
        self.assertEqual(actions, [None, "warn", "cancel", None, None])

    def test_unknown_resets_misses(self):
        actions, _ = run([False, None, False])
        self.assertNotIn("warn", actions)


class Pace(unittest.TestCase):
    def test_battery_looks_less_often(self):
        self.assertGreater(presence.pace(True, False)[1], presence.pace(False, False)[1])

    def test_power_saver_doubles_everything(self):
        self.assertEqual(presence.pace(True, True), tuple(2 * s for s in presence.PACE_BATTERY))

    def test_wait_grows_while_the_face_is_there(self):
        tracker = presence.Tracker()
        waits = []
        for _ in range(4):
            tracker.look(True)
            waits.append(tracker.delay(presence.PACE_AC))
        self.assertEqual(waits, [40, 80, 120, 120])

    def test_after_a_miss_looks_again_soon(self):
        tracker = presence.Tracker()
        tracker.look(False)
        self.assertEqual(tracker.delay(presence.PACE_BATTERY), 5)


if __name__ == "__main__":
    unittest.main()
