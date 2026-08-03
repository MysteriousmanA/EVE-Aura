# -*- coding: utf-8 -*-
import tkinter as tk
from eve_aura.services import ConfigManager, ScreenCapture
from eve_aura.services.config_manager import default_cache_dir
from eve_aura.utils.safe import safe_call

from .ui.view import UIEnhancementView


class UIEnhancementApp:
    """Owned-service standalone window for UI Enhancement."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("UI Enhancement")
        self.root.geometry("550x850")
        self.root.attributes("-topmost", True)
        self.config_manager = ConfigManager(default_cache_dir())
        self.screen_capture = ScreenCapture()
        self.view = UIEnhancementView(
            self.root,
            self.root,
            screen_capture=self.screen_capture,
            config_manager=self.config_manager,
        )
        self.view.root.pack(fill=tk.BOTH, expand=True)
        self._closed = False
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _close(self):
        if self._closed:
            return
        self._closed = True
        safe_call(self.view.shutdown)
        safe_call(self.config_manager.flush)
        safe_call(self.screen_capture.close)
        safe_call(self.root.destroy)

    def run(self):
        self.root.mainloop()


def main() -> None:
    app = UIEnhancementApp()
    app.run()


if __name__ == "__main__":
    main()
