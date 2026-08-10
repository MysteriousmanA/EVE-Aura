"""Detect numeric row bands inside a captured screen region.

Uses lightweight horizontal projection on an Otsu-thresholded binary
mask rather than OCR — no neural network inference, orders of magnitude
faster CPU-wise.  Frame-signature short-circuiting still avoids work on
pixel-identical ticks (the single biggest CPU saver).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np


Box = tuple[int, int, int, int]

# ── Frame-signature short-circuit ───────────────────────────────────
# Ratting list columns are byte-identical for dozens of consecutive
# ticks.  A cheap 16×16 quantised grayscale thumbnail lets us skip the
# entire processing pipeline on the common path.  Cost: ~256 bytes of
# thumbnail + a couple of integer reductions per tick; savings: the
# full threshold + projection + band-detection pipeline.
_FRAME_CACHE: dict[str, Any] = {"signature": None, "result": None, "polarity": None}


def _frame_signature(gray: np.ndarray) -> np.ndarray:
    """16×16 quantised thumbnail for cheap change detection."""
    thumb = cv2.resize(gray, (16, 16), interpolation=cv2.INTER_NEAREST)
    # Quantise to 4 levels so anti-aliasing noise doesn't trip the
    # signature while still catching real glyph changes.
    return (thumb >> 6).astype(np.uint8)


def _signature_matches(new_sig: np.ndarray) -> bool:
    """Single XOR + popcount on 256 bytes — negligible cost."""
    last = _FRAME_CACHE.get("signature")
    if last is None:
        return False
    return not bool(np.count_nonzero(new_sig != last))


@dataclass(frozen=True)
class DigitRowDetection:
    """Result of one row-band detection pass.

    ``texts`` and ``scores`` are always empty — this detector does not
    perform OCR.  They are kept for backward compatibility with code
    that destructures the result.
    """

    valid: bool
    count: int
    boxes: tuple[Box, ...] = ()
    polarity: str = "unknown"
    texts: tuple[str, ...] = ()
    scores: tuple[float, ...] = ()
    error: str | None = None


def count_digit_rows(
    image_bgr: np.ndarray | None,
    *,
    ocr_engine: Any | None = None,
    confidence_threshold: float = 0.65,
) -> DigitRowDetection:
    """Count how many rows of light/dark content exist in *image_bgr*.

    The *ocr_engine* and *confidence_threshold* parameters are accepted
    for backward compatibility but are unused — detection is pure numpy.
    """
    if image_bgr is None or not isinstance(image_bgr, np.ndarray):
        return DigitRowDetection(valid=False, count=0)
    if image_bgr.size == 0 or image_bgr.ndim not in (2, 3):
        return DigitRowDetection(valid=False, count=0)

    try:
        if image_bgr.ndim == 3:
            if image_bgr.shape[2] < 3:
                return DigitRowDetection(valid=False, count=0)
            gray = cv2.cvtColor(image_bgr[:, :, :3], cv2.COLOR_BGR2GRAY)
        else:
            gray = image_bgr

        height, width = gray.shape[:2]
        if height < 8 or width < 8:
            return DigitRowDetection(valid=False, count=0)

        # ── Frame-signature short-circuit ──
        # When the column is pixel-stable the cached result is reused.
        # This is the dominant CPU saver — static ratting columns skip
        # everything below for dozens of consecutive ticks.
        signature = _frame_signature(gray)
        if _signature_matches(signature) and _FRAME_CACHE.get("result") is not None:
            return _FRAME_CACHE["result"]

        # ── Auto-threshold with Otsu ──
        # Handles both light-text-on-dark-background (EVE default) and
        # the inverse without any polarity tuning.
        median = float(np.median(gray))
        if median < 128:
            _, binary = cv2.threshold(
                gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU,
            )
            polarity = "light"
        else:
            _, binary = cv2.threshold(
                gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU,
            )
            polarity = "dark"

        bands = _find_row_bands(binary, width, height)

        result = DigitRowDetection(
            valid=True,
            count=len(bands),
            boxes=tuple(bands),
            polarity=polarity,
        )
        # Only advance the cache after a successful run so a failing
        # pipeline can't poison it with a stale signature-to-result
        # mapping.
        _FRAME_CACHE["signature"] = signature
        _FRAME_CACHE["result"] = result
        _FRAME_CACHE["polarity"] = polarity
        return result
    except Exception as exc:
        detail = str(exc) or type(exc).__name__
        return DigitRowDetection(valid=False, count=0, error=detail)


def _find_row_bands(
    binary: np.ndarray,
    width: int,
    height: int,
) -> list[Box]:
    """Find contiguous horizontal bands of foreground pixels.

    Returns one ``(x, y, w, h)`` bounding box per detected row band.
    """
    # ── Clear edge margins so selection borders don't create phantom rows ──
    edge_margin = min(3, max(1, width // 30))
    if edge_margin > 0:
        binary[:, :edge_margin] = 0
        binary[:, width - edge_margin:] = 0

    # ── Horizontal projection — count foreground pixels per row ──
    min_pixels_per_row = max(2, int(round(width * 0.015)))
    row_bright = (binary > 0).sum(axis=1)
    has_content = row_bright >= min_pixels_per_row

    # ── Find 0→1 transitions (band starts) and 1→0 transitions (band ends) ──
    padded = np.pad(has_content, 1, constant_values=False)
    diffs = np.diff(padded.astype(np.int8))
    starts = np.where(diffs == 1)[0]
    ends = np.where(diffs == -1)[0]

    min_band_height = max(3, min(12, int(round(height * 0.015))))
    max_band_height = max(min_band_height, min(120, int(round(height * 0.55))))

    bands: list[Box] = []
    for y1, y2 in zip(starts, ends):
        band_height = y2 - y1
        if not (min_band_height <= band_height <= max_band_height):
            continue
        band_slice = binary[y1:y2]
        points = cv2.findNonZero(band_slice)
        if points is not None:
            x, rel_y, bw, bh = cv2.boundingRect(points)
            bands.append((x, y1 + rel_y, bw, bh))

    return bands
