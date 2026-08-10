# -*- coding: utf-8 -*-
from __future__ import annotations

import unittest
from unittest.mock import patch

from eve_aura.modules.threat_check.services import zkb_api
from eve_aura.modules.threat_check.services.zkb_api import (
    CharacterNotFoundError,
    ZkbError,
    fetch_danger_ratio,
    resolve_character_id,
)


class ResolveCharacterIdTests(unittest.TestCase):
    @patch.object(zkb_api, "_get_json")
    def test_returns_first_character_match(self, mock_get_json) -> None:
        mock_get_json.return_value = [
            {"id": 2123033789, "name": "mysteriousmanaa", "type": "character"},
            {"id": 123, "name": "Some Corp", "type": "corporation"},
        ]
        self.assertEqual(resolve_character_id("mysteriousmanaa"), 2123033789)
        mock_get_json.assert_called_once_with("/autocomplete/mysteriousmanaa/")

    @patch.object(zkb_api, "_get_json")
    def test_no_character_raises(self, mock_get_json) -> None:
        mock_get_json.return_value = [
            {"id": 123, "name": "Some Corp", "type": "corporation"}
        ]
        with self.assertRaises(CharacterNotFoundError):
            resolve_character_id("nobody")

    @patch.object(zkb_api, "_get_json")
    def test_non_list_raises(self, mock_get_json) -> None:
        mock_get_json.return_value = {"error": "invalid"}
        with self.assertRaises(CharacterNotFoundError):
            resolve_character_id("nobody")


class FetchDangerRatioTests(unittest.TestCase):
    @patch.object(zkb_api, "_get_json")
    def test_returns_ratio(self, mock_get_json) -> None:
        mock_get_json.return_value = {"dangerRatio": 42}
        self.assertEqual(fetch_danger_ratio(2123033789), 42)

    @patch.object(zkb_api, "_get_json")
    def test_missing_ratio_raises(self, mock_get_json) -> None:
        mock_get_json.return_value = {"other": 1}
        with self.assertRaises(ZkbError):
            fetch_danger_ratio(2123033789)


class ColorForTests(unittest.TestCase):
    def test_threshold_boundaries(self) -> None:
        from eve_aura.core.design import DANGER_RED, SUCCESS_GREEN
        from eve_aura.modules.threat_check.ui.view import _color_for

        self.assertEqual(_color_for(0), SUCCESS_GREEN)
        self.assertEqual(_color_for(49), SUCCESS_GREEN)
        self.assertEqual(_color_for(50), DANGER_RED)
        self.assertEqual(_color_for(100), DANGER_RED)


if __name__ == "__main__":
    unittest.main()
