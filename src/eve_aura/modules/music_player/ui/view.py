# -*- coding: utf-8 -*-
"""MP3 player styled view for the music_player module."""

from __future__ import annotations

import os
import random
import tkinter as tk
from tkinter import filedialog, ttk

from eve_aura.core.design import PRIMARY_BLUE, DANGER_RED, SUCCESS_GREEN
from eve_aura.ui.collapsible import CollapsibleSection


DARK_PANEL_BG = "#1f2430"
DARK_PANEL_FG = "#e6e6e6"
ACCENT_FG = "#7cc4ff"

# Play modes
MODE_SEQUENCE = "顺序播放"
MODE_RANDOM = "随机播放"
MODE_SINGLE_LOOP = "单曲循环"
MODES = (MODE_SEQUENCE, MODE_RANDOM, MODE_SINGLE_LOOP)


def _fmt_time(seconds: float) -> str:
    if seconds is None or seconds < 0:
        return "00:00"
    total = int(seconds)
    minutes, secs = divmod(total, 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return f"{hours:d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _track_name(path: str) -> str:
    return os.path.basename(path)


class MusicPlayerView:
    """Embedded MP3 player UI."""

    def __init__(self, parent, audio_service=None, log=None, config_manager=None) -> None:
        self.parent = parent
        self.audio = audio_service
        self.log = log
        self.config_manager = config_manager

        from ..services.player import Player

        self.player = Player(audio_service)
        self.player.set_on_track_end(self._on_track_end)

        # Cache the pygame module reference once instead of importing it
        # inside the high-frequency poll loop / detect callbacks.
        try:
            import pygame as _pygame

            self._pygame = _pygame
        except Exception:
            self._pygame = None

        self._duration: float | None = None
        self._seeking = False
        # True while the user is dragging the progress slider — suppresses
        # the periodic polling update that would otherwise yank the
        # slider back to the live playback position.
        self._user_dragging = False
        self._poll_id = None

        # Current play mode (sequence / random / single-loop).
        self._mode = MODE_SEQUENCE

        # Drag-and-drop state for reordering the playlist listbox.
        self._drag_index: int | None = None
        self._drag_pending = False
        self._drag_moved = False

        # True only while an alert suspended playback we ourselves started.
        self._alert_was_playing = False
        # False until the persisted volume has been applied; any earlier
        # Scale callbacks (e.g. the initial set() in _build_ui) are
        # ignored so they cannot overwrite the user's saved volume.
        self._volume_ready = False

        self.frame = ttk.Frame(parent, padding=14)
        self._build_ui()
        self._load_persisted_playlist()
        self._refresh_state()
        self._schedule_poll()

    # ── UI construction ───────────────────────────────────────────

    def _build_ui(self) -> None:
        main = self.frame

        # Title
        ttk.Label(
            main,
            text="音乐播放",
            font=("Microsoft YaHei UI", 14, "bold"),
        ).pack(anchor="w", pady=(0, 10))

        # --- Display panel (dark, player-style) ---
        display = tk.Frame(
            main,
            bg=DARK_PANEL_BG,
            bd=0,
            highlightthickness=0,
        )
        display.pack(fill=tk.X, pady=(0, 10), ipadx=14, ipady=14)

        self.title_var = tk.StringVar(value="未选择曲目")
        self.title_label = tk.Label(
            display,
            textvariable=self.title_var,
            bg=DARK_PANEL_BG,
            fg=DARK_PANEL_FG,
            font=("Microsoft YaHei UI", 11, "bold"),
            anchor="w",
        )
        self.title_label.pack(fill=tk.X, pady=(0, 8))

        # Progress slider
        slider_row = tk.Frame(display, bg=DARK_PANEL_BG, highlightthickness=0)
        slider_row.pack(fill=tk.X, pady=(0, 4))

        self.time_var = tk.StringVar(value="00:00 / 00:00")
        self.progress = ttk.Scale(
            slider_row,
            from_=0,
            to=100,
            orient="horizontal",
            command=self._on_seek,
        )
        self.progress.pack(side=tk.LEFT, fill=tk.X, expand=True)
        # Suppress polling overrides while the user drags the slider;
        # perform the actual seek on release.
        self.progress.bind("<ButtonPress-1>", self._on_seek_press, add="+")
        self.progress.bind("<ButtonRelease-1>", self._on_seek_release, add="+")

        self.time_label = tk.Label(
            slider_row,
            textvariable=self.time_var,
            bg=DARK_PANEL_BG,
            fg=DARK_PANEL_FG,
            font=("Consolas", 9),
            width=14,
            anchor="e",
        )
        self.time_label.pack(side=tk.LEFT, padx=(10, 0))

        # --- Controls row ---
        controls = ttk.Frame(main)
        controls.pack(pady=(0, 8))

        self.prev_btn = ttk.Button(
            controls, text="⏮ 上一首", width=9, command=self._on_previous
        )
        self.prev_btn.pack(side=tk.LEFT, padx=4)

        self.play_btn = ttk.Button(
            controls,
            text="▶ 播放",
            width=9,
            command=self._on_play_pause,
            style="Accent.TButton",
        )
        self.play_btn.pack(side=tk.LEFT, padx=4)

        self.stop_btn = ttk.Button(
            controls, text="■ 停止", width=9, command=self._on_stop
        )
        self.stop_btn.pack(side=tk.LEFT, padx=4)

        self.next_btn = ttk.Button(
            controls, text="⏭ 下一首", width=9, command=self._on_next
        )
        self.next_btn.pack(side=tk.LEFT, padx=4)

        # Play-mode selector
        ttk.Label(controls, text="模式").pack(side=tk.LEFT, padx=(12, 4))
        self.mode_var = tk.StringVar(value=MODE_SEQUENCE)
        self.mode_box = ttk.Combobox(
            controls,
            textvariable=self.mode_var,
            values=list(MODES),
            state="readonly",
            width=8,
            justify="center",
        )
        self.mode_box.current(0)
        self.mode_box.pack(side=tk.LEFT, padx=4)

        # --- Volume row ---
        volume_row = ttk.Frame(main)
        volume_row.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(volume_row, text="音量", width=4).pack(side=tk.LEFT)
        self.volume = ttk.Scale(
            volume_row,
            from_=0,
            to=100,
            orient="horizontal",
            command=self._on_volume,
        )
        # Use the constructor value instead of set() so the initial
        # position does NOT fire the -command callback and clobber the
        # persisted volume before _load_persisted_playlist runs.
        self.volume.set(70)
        self.volume.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 6))

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(volume_row, textvariable=self.status_var, width=10).pack(
            side=tk.LEFT
        )

        # --- Playlist ---
        playlist_frame = CollapsibleSection(main, "播放列表", config_manager=self.config_manager, namespace="music_player")
        playlist_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 0))

        list_row = ttk.Frame(playlist_frame.body)
        list_row.pack(fill=tk.BOTH, expand=True)

        self.listbox = tk.Listbox(
            list_row,
            selectmode=tk.SINGLE,
            activestyle="dotbox",
            font=("Microsoft YaHei UI", 9),
            bd=0,
            highlightthickness=1,
            highlightbackground="#cccccc",
        )
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._on_list_select)
        self.listbox.bind("<Double-Button-1>", self._on_list_double)
        # Drag-and-drop reordering
        self.listbox.bind("<ButtonPress-1>", self._on_drag_start, add="+")
        self.listbox.bind("<B1-Motion>", self._on_drag_motion, add="+")
        self.listbox.bind("<ButtonRelease-1>", self._on_drag_release, add="+")

        scrollbar = ttk.Scrollbar(
            list_row, orient="vertical", command=self.listbox.yview
        )
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.configure(yscrollcommand=scrollbar.set)

        # Playlist actions
        action_row = ttk.Frame(playlist_frame.body)
        action_row.pack(fill=tk.X, pady=(8, 0))

        ttk.Button(action_row, text="添加文件", command=self._on_add).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(action_row, text="添加目录", command=self._on_add_dir).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(
            action_row, text="移除选中", command=self._on_remove
        ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(action_row, text="清空", command=self._on_clear).pack(
            side=tk.LEFT
        )

    # ── Playlist helpers ──────────────────────────────────────────

    def _reload_listbox(self) -> None:
        self.listbox.delete(0, tk.END)
        for path in self.player.playlist.items:
            self.listbox.insert(tk.END, _track_name(path))
        # Mark the currently-playing track via the active row (dotted
        # underline) instead of forcing a selection. Keeping selection
        # separate from "current track" is what lets the user click /
        # double-click other rows — otherwise every refresh re-selects
        # the playing row and swallows the just-clicked one.
        idx = self.player.playlist.index
        if 0 <= idx < self.listbox.size():
            self.listbox.activate(idx)

    def _add_paths(self, paths) -> None:
        added = 0
        for path in paths:
            if path.lower().endswith((".mp3", ".wav", ".ogg")) and os.path.isfile(path):
                self.player.playlist.add(path)
                added += 1
        if added:
            self._persist_playlist()
            self._reload_listbox()
            self._set_status(f"已添加 {added} 首曲目")

    # ── persistence helpers ──────────────────────────────────────

    def _load_persisted_playlist(self) -> None:
        """Restore the playlist and volume from cache/music.json on startup."""
        from ..services.cache import load_tracks, load_volume

        tracks = load_tracks()
        added = 0
        for track in tracks:
            if os.path.isfile(track):
                self.player.playlist.add(track)
                added += 1
        if added:
            self._reload_listbox()
            if self.log is not None:
                self.log.info("Restored %d music tracks from cache", added)

        # Restore volume (cache stores 0.0–1.0; the slider uses 0–100).
        volume = load_volume(default=0.7)
        self.player.volume = volume
        self.volume.set(int(round(volume * 100)))
        # Only now allow _on_volume to persist changes — the set() above
        # would otherwise write the just-loaded value straight back to
        # disk (harmless on its own, but more importantly any earlier
        # Scale callbacks during _build_ui have already been suppressed).
        self._volume_ready = True

    def _persist_playlist(self) -> None:
        from ..services.cache import save_tracks

        save_tracks(list(self.player.playlist.items), volume=self.player.volume)

    # ── Control handlers ──────────────────────────────────────────

    def _on_play_pause(self) -> None:
        if self.player.is_playing():
            self.player.pause()
            self._set_status("已暂停")
        else:
            if self.player.playlist.current() is None and self.player.playlist.items:
                self.player.playlist.select(0)
            ok = self.player.play()
            if ok:
                self._load_duration()
                self._set_status("正在播放")
            else:
                self._set_status("无法播放")
        self._refresh_state()

    def _on_stop(self) -> None:
        self.player.stop()
        self._set_status("已停止")
        self._refresh_state()

    def _on_next(self) -> None:
        if self._advance(manual=True):
            self._load_duration()
            self._set_status("正在播放")
        else:
            self._set_status("播放列表为空")
        self._refresh_state()

    def _on_previous(self) -> None:
        if self._step_back():
            self._load_duration()
            self._set_status("正在播放")
        else:
            self._set_status("播放列表为空")
        self._refresh_state()

    def _on_volume(self, value: str) -> None:
        self.player.volume = float(value) / 100.0
        # Ignore callbacks that fire before the persisted volume has
        # been loaded — otherwise the initial set(70) in _build_ui
        # overwrites the user's saved volume with 0.7.
        if not self._volume_ready:
            return
        from ..services.cache import save_volume

        save_volume(self.player.volume)

    def _on_seek(self, value: str) -> None:
        # Live drag: just update the time label; the actual seek is
        # committed on release to avoid stampeding the decoder with a
        # seek per pixel of drag.
        if self._duration is None:
            return
        seconds = float(value)
        self.time_var.set(
            f"{_fmt_time(seconds)} / {_fmt_time(self._duration)}"
        )

    def _on_seek_press(self, _event) -> None:
        self._user_dragging = True

    def _on_seek_release(self, _event) -> None:
        self._user_dragging = False
        if self._duration is None:
            return
        seconds = float(self.progress.get())
        self.player.seek(seconds)
        # Re-stamp the time display so it matches the committed position.
        self.time_var.set(
            f"{_fmt_time(seconds)} / {_fmt_time(self._duration)}"
        )

    def _on_list_select(self, _event=None) -> None:
        # Keep the user's selection intact; do NOT reload the listbox here.
        # Rebuilding would reset the active row to the currently playing
        # track and swallow the just-clicked selection, breaking double-
        # click-to-play.
        return

    def _on_list_double(self, _event=None) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        index = sel[0]
        if self.player.select(index):
            self._load_duration()
            self._set_status("正在播放")
        self._refresh_state()

    def _on_add(self) -> None:
        paths = filedialog.askopenfilenames(
            title="选择音频文件",
            filetypes=[("音频文件", "*.mp3 *.wav *.ogg"), ("所有文件", "*.*")],
        )
        if paths:
            self._add_paths(paths)

    def _on_add_dir(self) -> None:
        directory = filedialog.askdirectory(title="选择音频目录")
        if not directory:
            return
        from ..services.cache import expand_directory

        files = expand_directory(directory)
        if not files:
            self._set_status("目录中无支持格式的音频")
            return
        for path in files:
            self.player.playlist.add(path)
        self._persist_playlist()
        self._reload_listbox()
        self._set_status(f"已添加 {len(files)} 首曲目")

    def _on_remove(self) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        was_current = sel[0] == self.player.playlist.index
        if was_current:
            self.player.stop()
            self._duration = None
        self.player.playlist.remove(sel[0])
        self._persist_playlist()
        self._reload_listbox()
        self._refresh_state()
        self._set_status("已移除")

    def _on_clear(self) -> None:
        self.player.stop()
        self.player.playlist.clear()
        self._duration = None
        self._persist_playlist()
        self._reload_listbox()
        self._refresh_state()
        self._set_status("播放列表已清空")

    # ── play-mode aware navigation ───────────────────────────────

    @property
    def _mode(self) -> str:
        return self.mode_var.get() if hasattr(self, "mode_var") else MODE_SEQUENCE

    @_mode.setter
    def _mode(self, value: str) -> None:
        # Set during __init__ before mode_var exists; afterwards keep
        # the value in sync with the combobox.
        if hasattr(self, "mode_var"):
            self.mode_var.set(value)
        else:
            self.__dict__["_mode"] = value

    def _advance(self, manual: bool = False) -> bool:
        """Move to the next track according to the current mode."""
        pl = self.player.playlist
        if not pl.items:
            return False
        mode = self._mode
        if mode == MODE_SINGLE_LOOP and not manual:
            # Replay the same track.
            self.player.stop()
            return self.player.play()
        if mode == MODE_RANDOM:
            idx = pl.random_index(exclude_current=not manual)
            if idx is None:
                return False
            self.player.stop()
            pl.select(idx)
            return self.player.play()
        # Sequence: advance to the next index, wrapping back to the first
        # track at the end so playback continues looping.
        if pl.index < 0:
            self.player.stop()
            pl.select(0)
            return self.player.play()
        next_index = (pl.index + 1) % len(pl.items)
        self.player.stop()
        pl.select(next_index)
        return self.player.play()

    def _step_back(self) -> bool:
        pl = self.player.playlist
        if not pl.items:
            return False
        if pl.index <= 0:
            pl.select(len(pl.items) - 1)
        else:
            pl.select(pl.index - 1)
        self.player.stop()
        return self.player.play()

    # ── state / polling ──────────────────────────────────────────

    def _load_duration(self) -> None:
        self._duration = self.player.get_duration()
        if self._duration is not None:
            self.progress.configure(to=self._duration)
            current = self.player.get_position() or 0.0
            self.progress.set(current)
        else:
            self.progress.configure(to=100.0)

    def _on_track_end(self) -> None:
        if self.player.playlist.items:
            if self._advance(manual=False):
                self._load_duration()
                self._set_status("正在播放")
            else:
                self._set_status("播放结束")
                self._refresh_state()

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    # ── drag-and-drop reordering ─────────────────────────────────

    def _on_drag_start(self, event) -> None:
        # Record the row the press landed on. Defer treating it as a
        # drag until the mouse actually moves, so a simple click (or
        # the first click of a double-click) still just selects the
        # row and does not rebuild — and therefore clear — the listbox.
        self._drag_index = self.listbox.nearest(event.y)
        self._drag_pending = True
        self._drag_moved = False
        if 0 <= self._drag_index < self.listbox.size():
            self.listbox.activate(self._drag_index)

    def _on_drag_motion(self, event) -> None:
        if not self._drag_pending or self._drag_index is None:
            return
        target = self.listbox.nearest(event.y)
        if not (0 <= target < self.listbox.size()):
            return
        if target == self._drag_index:
            return
        self._drag_moved = True
        # Live reordering: move the entry text, keep the cursor in sync.
        text = self.listbox.get(self._drag_index)
        self.listbox.delete(self._drag_index)
        self.listbox.insert(target, text)
        self._drag_index = target
        self.listbox.activate(target)

    def _on_drag_release(self, event) -> None:
        pending = self._drag_pending
        moved = self._drag_moved
        self._drag_pending = False
        self._drag_moved = False
        self._drag_index = None
        # Only commit a reorder when the mouse actually moved during the
        # press-release cycle.  Otherwise this was a plain click (or the
        # first click of a double-click) and rebuilding here would clear
        # the selection the subsequent <Double-Button-1> handler needs.
        if not pending or not moved:
            return
        # Pull the final order from the listbox (text only); map back to
        # the playlist items via their basenames is unreliable, so we
        # instead reorder the underlying playlist by tracking where the
        # drag started.  Because the listbox text was already moved, we
        # rebuild the playlist by re-reading original items in the new
        # order using basename matching against the displayed listbox.
        displayed = [self.listbox.get(i) for i in range(self.listbox.size())]
        items = list(self.player.playlist.items)
        # Build ordered items: match each displayed entry to its source
        # path by basename.  Duplicate basenames are disambiguated by
        # popping matched entries from the pool.
        pool = [p for p in items]
        ordered: list[str] = []
        for name in displayed:
            match = None
            for i, p in enumerate(pool):
                if _track_name(p) == name:
                    match = pool.pop(i)
                    break
            if match is not None:
                ordered.append(match)
        # Preserve any unmatched (shouldn't happen) at the tail.
        ordered.extend(pool)
        # Apply the new order to the playlist while keeping the active
        # cursor pointed at the currently-playing track.
        current_path = self.player.current_path()
        self.player.playlist._items = list(ordered)
        if current_path is not None:
            try:
                new_idx = ordered.index(current_path)
                self.player.playlist._index = new_idx
            except ValueError:
                self.player.playlist._index = -1
        self._persist_playlist()
        self._reload_listbox()
        self._drag_pending = False
        self._drag_index = None

    def _refresh_state(self) -> None:
        self._reload_listbox()
        path = self.player.current_path()
        if path:
            self.title_var.set(_track_name(path))
        else:
            self.title_var.set("未选择曲目")
        if self.player.is_playing():
            self.play_btn.configure(text="⏸ 暂停")
        elif self.player.is_paused():
            self.play_btn.configure(text="▶ 继续")
        else:
            self.play_btn.configure(text="▶ 播放")

    def _detect_track_end(self) -> bool:
        pygame = self._pygame
        if pygame is None:
            return False
        try:
            busy = pygame.mixer.music.get_busy()
        except Exception:
            return False
        return self.player.is_playing() and not busy

    def _schedule_poll(self) -> None:
        # State-aware cadence: poll frequently only while actively
        # playing (we need to detect the natural end + update the
        # progress slider). When idle / paused / stopped there is
        # nothing time-sensitive to do, so a 1 Hz heartbeat keeps the
        # wakeups — and the CPU — low.
        if self.player.is_playing():
            delay_ms = 250
        else:
            delay_ms = 1000
        self._poll_id = self.frame.after(delay_ms, self._poll)

    def _poll(self) -> None:
        try:
            if self._detect_track_end():
                # Treat natural end (not a user stop / pause).
                self.player.tell_track_end()
                self._refresh_state()
            else:
                self._update_progress()
        except Exception:
            if self.log is not None:
                self.log.debug("music poll error", exc_info=True)
        finally:
            self._schedule_poll()

    def _update_progress(self) -> None:
        # Don't fight the user: while they're dragging the slider, the
        # position shown must reflect their pointer, not the engine.
        if self._user_dragging:
            return
        if self._duration is None or not self.player.is_playing():
            return
        pos = self.player.get_position()
        if pos is None:
            return
        self._seeking = True
        try:
            self.progress.set(pos)
        finally:
            self._seeking = False
        self.time_var.set(
            f"{_fmt_time(pos)} / {_fmt_time(self._duration)}"
        )

    # ── shutdown ─────────────────────────────────────────────────

    # ── alert yield / restore ────────────────────────────────────
    #
    # When a local alert fires, the alert module publishes
    # LOCAL_ALERT_TRIGGERED with the alert duration. The module routes
    # the handlers onto the Tk thread via shell.root.after. Only music
    # that was actually playing when the alert arrived is resumed.

    def pause_for_alert(self) -> None:
        if self.player.is_playing():
            self.player.pause()
            self._alert_was_playing = True
            self._set_status("预警：已暂停音乐")
            self._refresh_state()
        else:
            self._alert_was_playing = False

    def resume_after_alert(self) -> None:
        if getattr(self, "_alert_was_playing", False):
            self._alert_was_playing = False
            if self.player.is_paused():
                self.player.play()
                self._set_status("预警结束：恢复播放")
                self._refresh_state()

    def shutdown(self) -> None:
        if self._poll_id is not None:
            try:
                self.frame.after_cancel(self._poll_id)
            except Exception:
                pass
            self._poll_id = None
        # Best-effort final persist of the volume so the last adjustment
        # survives even if the very last -command callback was lost.
        if self._volume_ready:
            try:
                from ..services.cache import save_volume

                save_volume(self.player.volume)
            except Exception:
                pass
        self.player.shutdown()