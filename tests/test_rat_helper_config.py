from __future__ import annotations

import unittest

from eve_aura.modules.rat_helper.config.config import (
    _coerce_region_value,
    _migrate_old_keys,
)


class RatHelperConfigTests(unittest.TestCase):
    def test_old_pixel_fields_are_removed_without_losing_region(self) -> None:
        migrated = _migrate_old_keys(
            {
                "blackness_ranges": [[65, 80]],
                "alert_count": 2,
                "preview_white": True,
                "interval": 1.5,
                "capture_region": [1, 2, 100, 80],
                "enabled": True,
            }
        )

        self.assertNotIn("blackness_ranges", migrated)
        self.assertNotIn("alert_count", migrated)
        self.assertEqual(migrated["expected_count"], 5)
        self.assertEqual(migrated["interval"], 1.5)
        self.assertEqual(migrated["capture_region"], [1, 2, 100, 80])

    def test_new_numeric_settings_are_bounded(self) -> None:
        self.assertEqual(_coerce_region_value("expected_count", 0), 1)
        self.assertEqual(_coerce_region_value("expected_count", 120), 99)
        self.assertIsNone(_coerce_region_value("stability_samples", 30))
        self.assertEqual(_coerce_region_value("interval", 0.01), 0.2)

    def test_removed_confirmation_settings_are_dropped_from_old_cache(self) -> None:
        migrated = _migrate_old_keys(
            {"stability_samples": 3, "zero_stability_samples": 4}
        )

        self.assertNotIn("stability_samples", migrated)
        self.assertNotIn("zero_stability_samples", migrated)


if __name__ == "__main__":
    unittest.main()
