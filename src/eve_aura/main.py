"""Packaged application bootstrap."""

import ctypes
import multiprocessing
import os
import sys
import warnings


warnings.filterwarnings(
    "ignore",
    category=UserWarning,
    message="pkg_resources is deprecated",
)


def _enable_windows_high_dpi() -> None:
    """Enable DPI awareness before importing tkinter through the core app."""
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_enable_windows_high_dpi()

# Ensure src/ is importable both from source and from the PyInstaller bundle.
_script_dir = os.path.dirname(os.path.abspath(__file__))
_src_dir = os.path.dirname(_script_dir)
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from eve_aura.core.app import main


if __name__ == "__main__":
    # This must run before main() creates pools in a frozen Windows process.
    multiprocessing.freeze_support()
    main()
