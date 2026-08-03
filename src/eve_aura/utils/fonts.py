"""Centralised font helpers.

Every widget that needs a custom font (size / weight) should go through
these functions so that all fonts stay proportional to ``TkDefaultFont``.
When the shell adjusts ``TkDefaultFont`` on window resize, every font
derived from ``scaled_font()`` follows automatically.
"""

from __future__ import annotations

import tkinter.font as tkfont

_FAMILY = "Microsoft YaHei"


def _default_size() -> int:
    """Current size of TkDefaultFont (the global scaling anchor)."""
    try:
        return tkfont.nametofont("TkDefaultFont").cget("size")
    except Exception:
        return 12


def scaled_font(ratio: float = 1.0, bold: bool = False) -> tuple:
    """Return a font tuple whose size is *ratio* × the current default size.

    ``ratio=1.0`` gives the same size as a plain Label / Button.
    ``ratio=1.5, bold=True`` gives a bold font 1.5× larger.
    """
    size = max(7, int(_default_size() * ratio))
    return (_FAMILY, size, "bold") if bold else (_FAMILY, size)


def scaled_dimension(ratio: float = 1.0) -> int:
    """Return a pixel dimension proportional to the current default font size.

    ``ratio=1.0`` returns roughly the font size in pixels (e.g. 20 at base).
    Use this for widget widths, heights, padding, and margins that should
    scale with the window.

    Examples at base font 20::

        scaled_dimension(9.0)   → 180  (sidebar width)
        scaled_dimension(4.0)   →  80  (canvas min height)
        scaled_dimension(0.5)   →  10  (small margin)
    """
    return max(1, int(_default_size() * ratio))


def font(size: int, weight: str | None = None) -> tuple:
    """Legacy signature kept for backward compatibility — prefer
    ``scaled_font()`` for new code.  Returns a font tuple at the
    given **absolute** point size."""
    if weight:
        return (_FAMILY, size, weight)
    return (_FAMILY, size)
