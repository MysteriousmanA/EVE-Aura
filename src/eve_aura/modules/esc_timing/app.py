# -*- coding: utf-8 -*-
import tkinter as tk
from .ui.view import EscTimingView


class EscTimingApp:
    """远征计时模块（独立窗口）"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("远征计时")
        self.root.geometry("600x420")
        self.view = EscTimingView(self.root)
        self.view.frame.pack(fill=tk.BOTH, expand=True)

    def run(self):
        self.root.mainloop()


def main() -> None:
    EscTimingApp().run()


if __name__ == "__main__":
    main()


__all__ = ["EscTimingApp", "main"]
