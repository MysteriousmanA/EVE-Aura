from __future__ import annotations

import unittest

from eve_aura.modules.multi_window.config import ThumbnailConfiguration
from eve_aura.modules.multi_window.cycling import next_client
from eve_aura.modules.multi_window.hotkeys import MOD_CONTROL, MOD_SHIFT, parse_hotkey


class MultiWindowConfigTests(unittest.TestCase):
    def test_round_trip_preserves_original_unknown_settings(self) -> None:
        raw = {
            "ConfigVersion": 3,
            "ThumbnailSize": {"Width": 400, "Height": 225},
            "FpsLimiterSettings": {"Enabled": True, "Limit": 30},
            "PremiumLicenseKey": "opaque-value",
        }
        saved = ThumbnailConfiguration.from_dict(raw).to_dict()
        self.assertEqual(saved["FpsLimiterSettings"], raw["FpsLimiterSettings"])
        self.assertEqual(saved["PremiumLicenseKey"], "opaque-value")
        self.assertEqual(saved["ThumbnailSize"]["Width"], 400)

    def test_v1_cycle_groups_are_migrated(self) -> None:
        config = ThumbnailConfiguration.from_dict({
            "ConfigVersion": 1,
            "CycleGroup1ForwardHotkeys": ["Ctrl+F1"],
            "CycleGroup1ClientsOrder": {"EVE - A": 1, "EVE - B": 2},
        })
        self.assertEqual(config.config_version, 3)
        self.assertEqual(config.cycle_groups[0].forward_hotkeys, ["Ctrl+F1"])
        self.assertEqual(list(config.cycle_groups[0].clients_order.values()), ["EVE - A", "EVE - B"])

    def test_cycle_wraps_in_both_directions(self) -> None:
        config = ThumbnailConfiguration.from_dict({
            "CycleGroups": [{"ClientsOrder": {"1": "A", "2": "B"}}]
        })
        group = config.cycle_groups[0]
        self.assertEqual(next_client(group, {"A", "B"}, "B"), "A")
        self.assertEqual(next_client(group, {"A", "B"}, "A", True), "B")

    def test_hotkey_parser_accepts_modifiers_and_function_keys(self) -> None:
        parsed = parse_hotkey("Ctrl + Shift + F12")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertTrue(parsed.modifiers & MOD_CONTROL)
        self.assertTrue(parsed.modifiers & MOD_SHIFT)
        self.assertEqual(parsed.key, 0x7B)
        self.assertIsNone(parse_hotkey("Ctrl+NotAKey"))


if __name__ == "__main__":
    unittest.main()
