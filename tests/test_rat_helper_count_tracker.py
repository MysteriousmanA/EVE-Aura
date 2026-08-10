from __future__ import annotations

import unittest

from eve_aura.modules.rat_helper.services.count_tracker import CountDropTracker


class CountDropTrackerTests(unittest.TestCase):
    def test_establishes_baseline_then_reports_each_drop_immediately(self) -> None:
        tracker = CountDropTracker(5)

        baseline = tracker.observe(5)
        self.assertTrue(baseline.changed)
        self.assertFalse(baseline.decreased)

        first_drop = tracker.observe(4)
        self.assertTrue(first_drop.decreased)
        self.assertEqual((first_drop.previous_count, first_drop.confirmed_count), (5, 4))

        self.assertFalse(tracker.observe(4).changed)
        second_drop = tracker.observe(3)
        self.assertTrue(second_drop.decreased)
        self.assertEqual(second_drop.decrease_by, 1)

    def test_all_downward_transitions_below_theory_trigger(self) -> None:
        transitions = ((3, 2), (3, 1), (3, 0), (2, 1), (2, 0), (1, 0))
        for previous, current in transitions:
            with self.subTest(previous=previous, current=current):
                tracker = CountDropTracker(3)
                tracker.observe(previous)
                update = tracker.observe(current)
                self.assertTrue(update.decreased)
                self.assertEqual(update.previous_count, previous)
                self.assertEqual(update.confirmed_count, current)

    def test_increase_updates_without_drop_and_can_arm_a_later_drop(self) -> None:
        tracker = CountDropTracker(5)
        tracker.observe(3)

        increase = tracker.observe(4)
        later_drop = tracker.observe(3)

        self.assertTrue(increase.changed)
        self.assertFalse(increase.decreased)
        self.assertTrue(later_drop.decreased)

    def test_invalid_and_out_of_range_observations_preserve_state(self) -> None:
        tracker = CountDropTracker(5)
        tracker.observe(5)

        self.assertFalse(tracker.observe(None, valid=False).valid)
        self.assertFalse(tracker.observe(6).valid)
        self.assertEqual(tracker.confirmed_count, 5)

    def test_zero_triggers_immediately(self) -> None:
        tracker = CountDropTracker(5)
        tracker.observe(1)
        update = tracker.observe(0)

        self.assertTrue(update.decreased)
        self.assertEqual(update.confirmed_count, 0)


if __name__ == "__main__":
    unittest.main()
