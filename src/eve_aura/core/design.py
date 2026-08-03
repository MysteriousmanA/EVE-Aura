"""Shared design tokens for EVE-Aura.

All modules should import colours from here rather than hardcoding hex values.
This keeps the visual language consistent across the application.

Usage::

    from eve_aura.core.design import PRIMARY_BLUE, SUCCESS_GREEN
    style.configure("Success.TButton", foreground=SUCCESS_GREEN)
"""

from __future__ import annotations

# ── Primary palette ─────────────────────────────────────────────────
PRIMARY_BLUE = "#0078d4"        # Main accent — active sidebar, primary actions

SUCCESS_GREEN = "#188038"       # Running / enabled / success
DANGER_RED = "#d93025"          # Error / stop / delete
WARNING_ORANGE = "#e37400"      # Warning / attention

# ── Semantic mappings ───────────────────────────────────────────────
# Sidebar tab buttons
ACTIVE_TAB_BG = PRIMARY_BLUE
ACTIVE_TAB_FG = "white"
INACTIVE_TAB_BG = "SystemButtonFace"
INACTIVE_TAB_FG = "black"