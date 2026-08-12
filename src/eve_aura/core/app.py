"""Application entry point.

Creates the ApplicationShell, registers all feature modules, and starts
the Tk mainloop.

Module loading is data-driven — add/remove a module by adding/removing
its class from the `MODULES` list below. No other files need editing.
"""

from __future__ import annotations

import warnings

warnings.filterwarnings("ignore", category=UserWarning, message="pkg_resources is deprecated")

from eve_aura.core.shell import ApplicationShell
from eve_aura.core.single_instance import SingleInstanceGuard

# All feature modules (imported here — the single registration point)
from eve_aura.modules.local_alert.module import LocalAlertModule
from eve_aura.modules.rat_helper.module import RatHelperModule
from eve_aura.modules.esc_timing.module import EscTimingModule
from eve_aura.modules.ui_enhancement.module import UIEnhancementModule
from eve_aura.modules.locate_window.module import LocateWindowModule
from eve_aura.modules.multi_window.module import MultiWindowModule
from eve_aura.modules.music_player.module import MusicPlayerModule
from eve_aura.modules.settings.module import SettingsModule
from eve_aura.modules.threat_check.module import ThreatCheckModule

# ── Module registration list ───────────────────────────────────────
# To disable a module, comment out its line.
# To add a new module, import it and add it here.
MODULES = [
    SettingsModule,
    LocalAlertModule,
    EscTimingModule,
    LocateWindowModule,
    MultiWindowModule,
    UIEnhancementModule,
    RatHelperModule,
    MusicPlayerModule,
    ThreatCheckModule,
]


def main() -> None:
    with SingleInstanceGuard() as instance_guard:
        if not instance_guard.acquire():
            return
        shell = ApplicationShell()
        shell.install_instance_wake_checker(instance_guard.consume_wake_request)
        shell.load_modules(*MODULES)
        shell.run()


if __name__ == "__main__":
    main()
