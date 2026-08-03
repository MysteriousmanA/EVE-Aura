"""Preset workflow coordinator for the Locate Window module."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Any, Callable, Mapping

from .preset_manager import (
    Preset,
    WindowPresetEntry,
    auto_generate_preset_name,
    delete_preset,
    load_all_presets,
    save_preset,
)


class PresetController:
    """Save and restore replica-window layouts without owning module lifecycle."""

    def __init__(
        self,
        root,
        window_factory,
        logger,
        set_status: Callable[[str], None],
        *,
        preset_loader: Callable[[], list[Preset]] = load_all_presets,
    ) -> None:
        self._root = root
        self._window_factory = window_factory
        self._log = logger
        self._set_status = set_status
        self._preset_loader = preset_loader

    def schedule_auto_restore(self, settings: Mapping[str, Any]) -> None:
        if not settings.get("auto_place_window"):
            return
        try:
            presets = self._preset_loader()
            if not presets:
                self._log.warning("快速启动：自动放置小窗失败 — 没有已保存的预设")
                return
            preset = presets[0]
            self._log.info("快速启动：自动放置小窗（恢复预设 '%s'）", preset.name)
            self._root.after(1200, lambda: self.apply_preset(preset))
        except Exception:
            self._log.exception("快速启动：自动放置小窗失败")

    def save_current(self) -> None:
        from .settings_bridge import get_settings
        from .shared_services import ReplicaWindowRegistry

        windows = ReplicaWindowRegistry().windows
        if not windows:
            self._set_status("没有打开的小窗，无法保存预设")
            return

        saved_regions = get_settings().saved_regions
        entries = [self._entry_from_window(window, saved_regions) for window in windows]
        auto_name = auto_generate_preset_name(entries)
        name = simpledialog.askstring(
            "保存预设",
            "请输入预设名称：",
            initialvalue=auto_name,
            parent=self._root,
        )
        if not name or not name.strip():
            return

        normalized_name = name.strip()
        save_preset(Preset(name=normalized_name, entries=entries))
        self._set_status(f"预设 '{normalized_name}' 已保存（{len(entries)} 个小窗）")
        self._log.info("Preset '%s' saved: %d windows", normalized_name, len(entries))

    def restore_selected(self) -> None:
        presets = self._preset_loader()
        if not presets:
            self._set_status("没有已保存的预设")
            return

        selected_name = self._show_selection_dialog(presets)
        if not selected_name:
            return
        preset = next((item for item in presets if item.name == selected_name), None)
        if preset is not None:
            self.apply_preset(preset)

    def apply_preset(self, preset: Preset) -> None:
        from .settings_bridge import get_settings
        from .window_seekers import ByTitleWindowSeeker

        saved_regions = get_settings().saved_regions
        restored = 0
        skipped = 0

        for entry in preset.entries:
            source_handle = self._find_source_window(entry, ByTitleWindowSeeker)
            if entry.source_title and source_handle is None:
                self._log.warning(
                    "预设恢复：源窗口 '%s' 未找到，跳过",
                    entry.source_title,
                )
                skipped += 1
                continue

            def configure(main_window, item=entry, handle=source_handle):
                self._apply_thumbnail(main_window, item, handle, saved_regions)
                main_window.resize(max(40, item.width), max(40, item.height))
                main_window.move(max(0, item.x), max(0, item.y))

            self._window_factory.create(use_hotkeys=False, configure=configure)
            restored += 1

        total = self._window_factory.active_count
        suffix = f"，跳过 {skipped} 个（源窗口不存在）" if skipped else ""
        self._set_status(f"预设已恢复：{restored} 个小窗{suffix}")
        self._log.info(
            "Preset '%s' restored: %d windows, %d skipped (total active: %d)",
            preset.name,
            restored,
            skipped,
            total,
        )

    @staticmethod
    def _entry_from_window(window, saved_regions) -> WindowPresetEntry:
        handle = window.current_thumbnail_window_handle
        source_title = handle.title or "" if handle is not None else ""
        region_name = ""
        try:
            active_region = window.thumbnail_panel.selected_region
            for saved_region in saved_regions:
                if saved_region.region == active_region:
                    region_name = saved_region.name
                    break
        except Exception:
            pass
        return WindowPresetEntry(
            source_title=source_title,
            region_name=region_name,
            width=window.width(),
            height=window.height(),
            x=window.x(),
            y=window.y(),
            is_black=bool(getattr(window, "is_black_mode", False)),
        )

    @staticmethod
    def _find_source_window(entry, seeker_class):
        if not entry.source_title:
            return None
        seeker = seeker_class(entry.source_title)
        seeker.owner_handle = 0
        seeker.refresh()
        matches = seeker.windows
        if not matches:
            return None
        return next(
            (match for match in matches if match.title == entry.source_title),
            matches[0],
        )

    @staticmethod
    def _apply_thumbnail(main_window, entry, source_handle, saved_regions) -> None:
        if entry.is_black or not entry.source_title:
            main_window.set_black_thumbnail()
            return
        if source_handle is None:
            return
        region = None
        if entry.region_name:
            region = next(
                (
                    saved_region.region
                    for saved_region in saved_regions
                    if saved_region.name == entry.region_name
                ),
                None,
            )
        main_window.set_thumbnail(source_handle, region)

    def _show_selection_dialog(self, presets: list[Preset]) -> str | None:
        result: list[str | None] = [None]
        dialog = tk.Toplevel(self._root)
        dialog.title("恢复预设")
        dialog.geometry("350x300")
        dialog.resizable(False, False)
        dialog.transient(self._root)
        dialog.grab_set()

        dialog.update_idletasks()
        x = self._root.winfo_rootx() + (self._root.winfo_width() - 350) // 2
        y = self._root.winfo_rooty() + (self._root.winfo_height() - 300) // 2
        dialog.geometry(f"+{x}+{y}")

        ttk.Label(dialog, text="请选择要恢复的预设：").pack(pady=(10, 5))
        list_frame = ttk.Frame(dialog)
        list_frame.pack(fill="both", expand=True, padx=10, pady=5)
        listbox = tk.Listbox(list_frame, selectmode=tk.SINGLE, exportselection=False)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)
        for preset in presets:
            listbox.insert(tk.END, f"{preset.name}  ({len(preset.entries)} 个小窗)")
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def accept() -> None:
            selection = listbox.curselection()
            if selection:
                result[0] = presets[selection[0]].name
            dialog.destroy()

        def remove_selected() -> None:
            selection = listbox.curselection()
            if not selection:
                return
            index = selection[0]
            name = presets[index].name
            if messagebox.askyesno(
                "删除预设",
                f"确定要删除预设 '{name}' 吗？",
                parent=dialog,
            ):
                delete_preset(name)
                listbox.delete(index)
                del presets[index]

        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)
        tk.Button(button_frame, text="恢复", command=accept, width=8).pack(side="left", padx=5)
        tk.Button(button_frame, text="删除", command=remove_selected, width=8).pack(side="left", padx=5)
        tk.Button(button_frame, text="取消", command=dialog.destroy, width=8).pack(side="left", padx=5)
        listbox.bind("<Double-Button-1>", lambda _event: accept())
        dialog.wait_window()
        return result[0]
