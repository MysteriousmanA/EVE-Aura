from __future__ import annotations

import unittest

import cv2
import numpy as np

from eve_aura.modules.rat_helper.services.digit_counter import (
    DigitRowDetection,
    count_digit_rows,
    _frame_signature,
    _find_row_bands,
)


def _make_rows(values: list[str], *, inverted: bool = False) -> np.ndarray:
    """Draw white (or black) text rows on a dark (or light) background."""
    background = 255 if inverted else 0
    foreground = 0 if inverted else 255
    image = np.full((180, 220, 3), background, dtype=np.uint8)
    for index, value in enumerate(values):
        cv2.putText(
            image,
            value,
            (14, 35 + index * 42),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (foreground, foreground, foreground),
            2,
            cv2.LINE_AA,
        )
    return image


class DigitRowCounterTests(unittest.TestCase):
    # ── Public API ─────────────────────────────────────────────────

    def test_counts_text_rows_as_bands(self) -> None:
        """Three visually distinct text rows → three row bands detected."""
        result = count_digit_rows(_make_rows(["12", "105", "7"]))

        self.assertTrue(result.valid)
        self.assertEqual(result.count, 3)
        self.assertEqual(len(result.boxes), 3)
        self.assertEqual(result.texts, ())   # no OCR = no texts
        self.assertEqual(result.scores, ())  # no OCR = no scores

    def test_supports_dark_digits_on_light_background(self) -> None:
        """Inverted image — Otsu auto-selects the correct polarity."""
        result = count_digit_rows(_make_rows(["5", "44"], inverted=True))

        self.assertTrue(result.valid)
        self.assertEqual(result.count, 2)

    def test_tall_selection_still_finds_rows(self) -> None:
        """A tall capture area with five widely spaced rows."""
        image = np.zeros((720, 220, 3), dtype=np.uint8)
        for index, value in enumerate(("15", "28", "31", "44", "59")):
            cv2.putText(
                image,
                value,
                (14, 70 + index * 100),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

        result = count_digit_rows(image)

        self.assertTrue(result.valid)
        self.assertEqual(result.count, 5)

    def test_blank_frame_is_valid_zero_count(self) -> None:
        """Pure black image → Otsu produces no foreground → zero bands."""
        frame = np.zeros((100, 160, 3), dtype=np.uint8)

        result = count_digit_rows(frame)

        self.assertTrue(result.valid)
        self.assertEqual(result.count, 0)

    def test_invalid_frame_is_not_reported_as_zero(self) -> None:
        """None and empty frames return invalid, not count=0."""
        self.assertFalse(count_digit_rows(None).valid)
        self.assertFalse(count_digit_rows(np.zeros((0, 0), dtype=np.uint8)).valid)

    def test_small_frame_returns_invalid(self) -> None:
        """Frames smaller than 8×8 are too small to contain text rows."""
        result = count_digit_rows(np.zeros((4, 4, 3), dtype=np.uint8))
        self.assertFalse(result.valid)

    # ── Frame signature ────────────────────────────────────────────

    def test_signature_detects_change(self) -> None:
        gray1 = np.zeros((100, 100), dtype=np.uint8)
        gray2 = gray1.copy()
        gray2[50, 50] = 255  # single pixel change

        sig1 = _frame_signature(gray1)
        sig2 = _frame_signature(gray2)

        self.assertFalse(np.array_equal(sig1, sig2))

    def test_signature_is_stable_for_same_input(self) -> None:
        gray = np.random.randint(0, 255, (100, 100), dtype=np.uint8)

        sig1 = _frame_signature(gray)
        sig2 = _frame_signature(gray)

        self.assertTrue(np.array_equal(sig1, sig2))

    def test_signature_cache_hit_on_static_frame(self) -> None:
        """Two consecutive identical frames return the same result object."""
        frame = _make_rows(["42", "15"])
        r1 = count_digit_rows(frame)
        r2 = count_digit_rows(frame)

        self.assertTrue(r1.valid)
        self.assertTrue(r2.valid)
        self.assertEqual(r1.count, r2.count)
        # The second call should be a cache hit — the cached DigitRowDetection
        # object itself is returned by identity.
        self.assertIs(r1, r2)

    # ── Row band detection ─────────────────────────────────────────

    def test_find_row_bands_returns_correct_boxes(self) -> None:
        """Bands must produce valid bounding boxes with non-zero dimensions."""
        binary = np.zeros((200, 100), dtype=np.uint8)
        # Draw three horizontal bars
        for y in (20, 80, 140):
            binary[y:y + 10, 10:80] = 255  # x=10..79, height=10

        bands = _find_row_bands(binary, width=100, height=200)

        self.assertEqual(len(bands), 3)
        for (x, y, w, h), expected_y in zip(bands, (20, 80, 140)):
            self.assertEqual(y, expected_y)
            self.assertGreater(w, 0)
            self.assertGreater(h, 0)

    def test_edge_margin_clears_left_and_right_borders(self) -> None:
        """Phantom rows from full-width edge pixels are suppressed."""
        binary = np.zeros((100, 60), dtype=np.uint8)
        # A thin vertical stripe right at the left edge
        binary[30:40, 0:2] = 255  # only 2px wide at very edge

        bands = _find_row_bands(binary.copy(), width=60, height=100)

        # edge_margin = min(3, max(1, 60//30)) = min(3, 2) = 2
        # The 2px edge is cleared, so this should produce no bands
        self.assertEqual(len(bands), 0)

    def test_min_band_height_filters_noise(self) -> None:
        """Single-row pixel lines below min_band_height are ignored."""
        binary = np.zeros((100, 80), dtype=np.uint8)
        binary[50, 20:60] = 255  # single row of bright pixels

        bands = _find_row_bands(binary, width=80, height=100)

        # min_band_height = max(3, min(12, int(round(100*0.015)))) = max(3, 1) = 3
        # Single row height = 1 < 3 → filtered out
        self.assertEqual(len(bands), 0)

    # ── Backward compatibility ─────────────────────────────────────

    def test_ocr_engine_parameter_is_accepted_and_ignored(self) -> None:
        """ocr_engine kwarg is kept for API compatibility, always unused."""
        result = count_digit_rows(
            _make_rows(["8"]),
            ocr_engine="not_a_real_engine",  # would crash if actually used
        )
        self.assertTrue(result.valid)
        self.assertEqual(result.count, 1)

    def test_confidence_threshold_parameter_is_accepted_and_ignored(self) -> None:
        """confidence_threshold kwarg is kept for API compatibility."""
        result = count_digit_rows(
            _make_rows(["99"]),
            confidence_threshold=0.999,
        )
        self.assertTrue(result.valid)
        self.assertEqual(result.count, 1)

    def test_result_dataclass_fields_are_accessible(self) -> None:
        """All DigitRowDetection fields exist and can be destructured."""
        r = count_digit_rows(_make_rows(["42"]))
        self.assertIsInstance(r.valid, bool)
        self.assertIsInstance(r.count, int)
        self.assertIsInstance(r.boxes, tuple)
        self.assertIsInstance(r.polarity, str)
        self.assertIsInstance(r.texts, tuple)
        self.assertIsInstance(r.scores, tuple)


if __name__ == "__main__":
    unittest.main()
