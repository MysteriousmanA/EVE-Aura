# -*- coding: utf-8 -*-
"""黑度范围双轴组件 — 上轴 0%-50%，下轴 50%-100%。

用户可在两轴上自定义划取黑度检测范围，范围可在两轴之间相互拖拽。
"""
import tkinter as tk
from tkinter import ttk

# 范围颜色调色板
RANGE_COLORS = [
    "#4A90D9", "#5CB85C", "#F0AD4E", "#D9534F",
    "#9B59B6", "#1ABC9C", "#E67E22", "#3498DB",
]
RANGE_COLOR_DIM = [
    "#7AB8F0", "#80D080", "#F5C76E", "#E88080",
    "#B980D0", "#50D8B8", "#F0A060", "#60B8F0",
]

HANDLE_W = 8
TRACK_Y = 32
TRACK_H = 18
HANDLE_Y1 = TRACK_Y - 7
HANDLE_Y2 = TRACK_Y + TRACK_H + 7
AXIS_MIN = 0.0          # 整轴下限
AXIS_MAX = 100.0        # 整轴上限
LOW_MAX = 50.0          # 上轴上限
HIGH_MIN = 50.0         # 下轴下限
MIN_RANGE_PCT = 2.0
DEFAULT_RANGE_PCT = 5.0
PAD_L = 42
PAD_R = 42
HANDLE_HIT_TOL = 5
CANVAS_HEIGHT = 95


def _axis_for_pct(pct: float) -> str:
    """根据百分比返回所在轴：'low' (0-50) 或 'high' (50-100)。50% 归入 high 轴。"""
    return "low" if pct < LOW_MAX else "high"


class BlacknessRangeAxis(tk.Frame):
    """黑度范围双轴组件。

    上轴 0%-50%，下轴 50%-100%。用户可以：
    - 点击轨道空白处添加新范围
    - 拖动端点调整范围边界
    - 拖动范围中部平移整个范围（可跨越 50% 边界）
    - 右键范围条删除该范围

    Usage::

        axis = BlacknessRangeAxis(parent, ranges=[[20, 40]], on_change=callback)
        axis.pack(fill=tk.X)
        ranges = axis.get_ranges()  # -> [[20.0, 40.0]]
    """

    def __init__(self, parent, ranges=None, on_change=None, **kwargs):
        super().__init__(parent, **kwargs)
        self._on_change = on_change
        self._ranges: list[list[float]] = []  # [[lo, hi], ...] 全体 0-100

        # 拖拽状态
        self._drag_kind = None          # 'left' | 'right' | 'move'
        self._drag_range_idx = -1
        self._drag_start_x = 0          # 像素 X（按下时所在画布）
        self._drag_canvas = None        # 当前拖拽所在的 canvas
        self._drag_start_lo = 0.0
        self._drag_start_hi = 0.0
        self._drag_start_canvas_w = 0
        self._hover_target = None
        self._pending_right_click = None

        self._build_ui()

        if ranges:
            self.set_ranges(ranges)
        else:
            self._draw()

    # ── public API ──────────────────────────────────────────────────

    def get_ranges(self) -> list[list[float]]:
        """返回当前范围列表的深拷贝，按 lo 排序。"""
        return sorted([list(r) for r in self._ranges], key=lambda r: r[0])

    def set_ranges(self, ranges: list):
        """设置范围列表并重绘。"""
        self._ranges = []
        for r in ranges:
            if isinstance(r, (list, tuple)) and len(r) == 2:
                lo, hi = float(r[0]), float(r[1])
                lo = max(AXIS_MIN, min(AXIS_MAX, lo))
                hi = max(AXIS_MIN, min(AXIS_MAX, hi))
                if hi - lo >= MIN_RANGE_PCT:
                    self._ranges.append([lo, hi])
        self._ranges.sort(key=lambda r: r[0])
        self._draw()
        self._notify()

    # ── 坐标转换（按子轴）────────────────────────────────────────────

    @staticmethod
    def _sub_range(axis: str) -> tuple[float, float]:
        return (AXIS_MIN, LOW_MAX) if axis == "low" else (HIGH_MIN, AXIS_MAX)

    def _track_width(self, canvas: tk.Canvas) -> float:
        w = max(100, canvas.winfo_width() - PAD_L - PAD_R)
        return w

    def _pct_to_x_on(self, canvas: tk.Canvas, pct: float, axis: str) -> float:
        sub_min, sub_max = self._sub_range(axis)
        frac = (pct - sub_min) / (sub_max - sub_min)
        return PAD_L + frac * self._track_width(canvas)

    def _x_to_pct_on(self, canvas: tk.Canvas, x: float, axis: str) -> float:
        sub_min, sub_max = self._sub_range(axis)
        tw = self._track_width(canvas)
        x = max(PAD_L, min(PAD_L + tw, x))
        frac = (x - PAD_L) / tw
        return sub_min + frac * (sub_max - sub_min)

    def _canvas_for_axis(self, axis: str) -> tk.Canvas:
        return self._low_canvas if axis == "low" else self._high_canvas

    # ── UI 构建 ─────────────────────────────────────────────────────

    def _build_ui(self):
        self._info_label = ttk.Label(
            self, text="点击数轴添加范围 · 拖动端点调整 · 拖动中部跨轴移动 · 右键删除",
            foreground="gray",
        )
        self._info_label.pack(anchor=tk.W, padx=2, pady=(0, 2))

        # 上轴 0-50
        self._low_header = ttk.Label(self, text="0% – 50%", foreground="#444")
        self._low_header.pack(anchor=tk.W, padx=2)
        self._low_canvas = tk.Canvas(
            self, height=CANVAS_HEIGHT,
            bg="#f5f5f5", highlightthickness=1,
            highlightbackground="#cccccc", cursor="tcross",
        )
        self._low_canvas.pack(fill=tk.X, expand=True)
        for evt in ("<Button-1>", "<B1-Motion>", "<ButtonRelease-1>",
                    "<Motion>", "<Button-3>"):
            self._low_canvas.bind(evt, self._make_handler("low", evt))
        self._low_canvas.bind("<Configure>",
                              lambda _: self._draw_axis("low"))

        # 下轴 50-100
        self._high_header = ttk.Label(self, text="50% – 100%", foreground="#444")
        self._high_header.pack(anchor=tk.W, padx=2, pady=(4, 0))
        self._high_canvas = tk.Canvas(
            self, height=CANVAS_HEIGHT,
            bg="#f5f5f5", highlightthickness=1,
            highlightbackground="#cccccc", cursor="tcross",
        )
        self._high_canvas.pack(fill=tk.X, expand=True)
        for evt in ("<Button-1>", "<B1-Motion>", "<ButtonRelease-1>",
                    "<Motion>", "<Button-3>"):
            self._high_canvas.bind(evt, self._make_handler("high", evt))
        self._high_canvas.bind("<Configure>",
                              lambda _: self._draw_axis("high"))

        # 底部按钮行
        btn_row = ttk.Frame(self)
        btn_row.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(btn_row, text="+ 添加范围", command=self._add_range_default).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(btn_row, text="清除全部", command=self._clear_all).pack(
            side=tk.LEFT, padx=2)

        self._range_list_label = ttk.Label(self, text="", wraplength=400)
        self._range_list_label.pack(anchor=tk.W, padx=2, pady=(3, 0))

    def _make_handler(self, axis: str, evt_name: str):
        """生成绑定到指定轴的事件处理器，event 上注入 .axis 属性。"""
        if evt_name == "<Button-1>":
            base = self._on_left_down
        elif evt_name == "<B1-Motion>":
            base = self._on_left_drag
        elif evt_name == "<ButtonRelease-1>":
            base = self._on_left_up
        elif evt_name == "<Motion>":
            base = self._on_motion
        elif evt_name == "<Button-3>":
            base = self._on_right_down
        else:
            base = lambda e: None

        def wrapped(event):
            event.axis = axis
            return base(event)
        return wrapped

    # ── 绘制 ────────────────────────────────────────────────────────

    def _draw(self):
        self._draw_axis("low")
        self._draw_axis("high")
        self._update_list_label()

    def _update_list_label(self):
        if self._ranges:
            parts = [f"范围{i+1}: {lo:.0f}%-{hi:.0f}%"
                     for i, (lo, hi) in enumerate(self._ranges)]
            self._range_list_label.config(text=" · ".join(parts))
        else:
            self._range_list_label.config(text="（暂无范围，点击数轴添加）")

    def _draw_axis(self, axis: str):
        canvas = self._canvas_for_axis(axis)
        canvas.delete("all")
        w = canvas.winfo_width()
        if w < 10:
            return
        sub_min, sub_max = self._sub_range(axis)
        tw = self._track_width(canvas)
        track_right = PAD_L + tw

        # 轨道背景
        canvas.create_rectangle(
            PAD_L, TRACK_Y, track_right, TRACK_Y + TRACK_H,
            fill="#e0e0e0", outline="#bbbbbb", tags="track",
        )

        # 50% 边界标记（两轴皆有）
        if sub_min < LOW_MAX < sub_max:
            bx = self._pct_to_x_on(canvas, LOW_MAX, axis)
            canvas.create_line(
                bx, TRACK_Y - 4, bx, TRACK_Y + TRACK_H + 4,
                fill="#cc0000", width=1, dash=(2, 2),
            )

        # 刻度与标签
        for pct in range(int(sub_min), int(sub_max) + 1, 10):
            x = self._pct_to_x_on(canvas, pct, axis)
            canvas.create_line(
                x, TRACK_Y + TRACK_H, x, TRACK_Y + TRACK_H + 8,
                fill="#888888", width=1,
            )
            canvas.create_text(
                x, TRACK_Y + TRACK_H + 18,
                text=str(pct), fill="#555555",
                font=("TkDefaultFont", 8), anchor=tk.N,
            )
        for pct in range(int(sub_min), int(sub_max) + 1, 5):
            if pct % 10 == 0:
                continue
            x = self._pct_to_x_on(canvas, pct, axis)
            canvas.create_line(
                x, TRACK_Y + TRACK_H, x, TRACK_Y + TRACK_H + 4,
                fill="#aaaaaa", width=1,
            )

        # 范围色条
        for i, (lo, hi) in enumerate(self._ranges):
            seg_lo = max(sub_min, lo)
            seg_hi = min(sub_max, hi)
            if seg_hi <= seg_lo:
                continue
            color = RANGE_COLORS[i % len(RANGE_COLORS)]
            x1 = self._pct_to_x_on(canvas, seg_lo, axis)
            x2 = self._pct_to_x_on(canvas, seg_hi, axis)

            canvas.create_rectangle(
                x1, TRACK_Y, x2, TRACK_Y + TRACK_H,
                fill=color, outline="",
                tags=("range", f"range_{i}_{axis}"),
            )

            # 仅当端点位于本子轴时绘制手柄
            if axis == _axis_for_pct(lo):
                canvas.create_rectangle(
                    x1 - HANDLE_W // 2, HANDLE_Y1,
                    x1 + HANDLE_W // 2, HANDLE_Y2,
                    fill=color, outline="#333333", width=1,
                    tags=("handle", f"left_{i}"),
                )
            if axis == _axis_for_pct(hi):
                canvas.create_rectangle(
                    x2 - HANDLE_W // 2, HANDLE_Y1,
                    x2 + HANDLE_W // 2, HANDLE_Y2,
                    fill=color, outline="#333333", width=1,
                    tags=("handle", f"right_{i}"),
                )

            # 在色条内显示百分比
            mid_x = (x1 + x2) / 2.0
            mid_y = TRACK_Y + TRACK_H / 2.0
            label_text = f"{lo:.0f}–{hi:.0f}%"
            canvas.create_text(
                mid_x, mid_y, text=label_text,
                fill="white", font=("TkDefaultFont", 8, "bold"),
                tags=("range_label", f"label_{i}_{axis}"),
            )

    # ── 命中检测（按轴）─────────────────────────────────────────────

    def _hit_test(self, x: float, y: float, axis: str) -> tuple | None:
        """返回 (range_idx, 'left'|'right'|'move') 或 None。"""
        canvas = self._canvas_for_axis(axis)
        sub_min, sub_max = self._sub_range(axis)

        # 端点手柄 — 端点必须落在本轴
        for i, (lo, hi) in enumerate(self._ranges):
            lx = self._pct_to_x_on(canvas, lo, axis) if axis == _axis_for_pct(lo) else None
            rx = self._pct_to_x_on(canvas, hi, axis) if axis == _axis_for_pct(hi) else None

            if lx is not None and abs(x - lx) <= HANDLE_W // 2 + HANDLE_HIT_TOL \
                    and HANDLE_Y1 - 3 <= y <= HANDLE_Y2 + 3:
                return (i, "left")
            if rx is not None and abs(x - rx) <= HANDLE_W // 2 + HANDLE_HIT_TOL \
                    and HANDLE_Y1 - 3 <= y <= HANDLE_Y2 + 3:
                return (i, "right")

        # 范围条内部 — 与本子轴有交集即可
        for i, (lo, hi) in enumerate(self._ranges):
            seg_lo = max(sub_min, lo)
            seg_hi = min(sub_max, hi)
            if seg_hi <= seg_lo:
                continue
            x1 = self._pct_to_x_on(canvas, seg_lo, axis)
            x2 = self._pct_to_x_on(canvas, seg_hi, axis)
            if (x1 + HANDLE_W // 2 <= x <= x2 - HANDLE_W // 2
                    and TRACK_Y - 3 <= y <= TRACK_Y + TRACK_H + 3):
                return (i, "move")

        return None

    # ── 鼠标事件 ────────────────────────────────────────────────────

    def _on_left_down(self, event):
        axis = event.axis
        hit = self._hit_test(event.x, event.y, axis)
        if hit is not None:
            i, kind = hit
            self._drag_kind = kind
            self._drag_range_idx = i
            self._drag_start_x = event.x
            self._drag_canvas = self._canvas_for_axis(axis)
            lo, hi = self._ranges[i]
            self._drag_start_lo = lo
            self._drag_start_hi = hi
            self._drag_start_axis = axis
            self._drag_canvas.config(cursor="sb_h_double_arrow"
                                     if kind in ("left", "right") else "fleur")
        else:
            # 点击空白区域 — 在按下所在的轴添加新范围
            pct = self._x_to_pct_on(self._canvas_for_axis(axis),
                                    event.x, axis)
            sub_min, sub_max = self._sub_range(axis)
            lo = max(sub_min, pct - DEFAULT_RANGE_PCT / 2.0)
            hi = min(sub_max, pct + DEFAULT_RANGE_PCT / 2.0)
            if hi - lo < MIN_RANGE_PCT:
                return
            self._ranges.append([lo, hi])
            self._ranges.sort(key=lambda r: r[0])
            self._draw()
            self._notify()

    def _on_left_drag(self, event):
        if self._drag_kind is None:
            return

        i = self._drag_range_idx
        if i < 0 or i >= len(self._ranges):
            return

        # 鼠标可能在另一轴上 — 用源轴的宽度换算位移
        src_canvas = self._drag_canvas
        src_axis = self._drag_start_axis

        # 当前指针实际所在的轴
        cur_axis = getattr(event, "axis", src_axis)
        cur_canvas = self._canvas_for_axis(cur_axis)

        # 计算百分比位移：在源轴上测量 start_x，在当前轴上测量当前 x
        start_pct = self._x_to_pct_on(src_canvas, self._drag_start_x, src_axis)
        cur_pct = self._x_to_pct_on(cur_canvas, event.x, cur_axis)
        dx_pct = cur_pct - start_pct

        lo, hi = self._ranges[i]

        if self._drag_kind == "left":
            new_lo = self._drag_start_lo + dx_pct
            new_lo = max(AXIS_MIN, min(hi - MIN_RANGE_PCT, new_lo))
            self._ranges[i][0] = new_lo
        elif self._drag_kind == "right":
            new_hi = self._drag_start_hi + dx_pct
            new_hi = max(lo + MIN_RANGE_PCT, min(AXIS_MAX, new_hi))
            self._ranges[i][1] = new_hi
        elif self._drag_kind == "move":
            width = self._drag_start_hi - self._drag_start_lo
            new_lo = self._drag_start_lo + dx_pct
            new_hi = new_lo + width
            if new_lo < AXIS_MIN:
                new_lo = AXIS_MIN
                new_hi = AXIS_MIN + width
            if new_hi > AXIS_MAX:
                new_hi = AXIS_MAX
                new_lo = AXIS_MAX - width
            self._ranges[i][0] = new_lo
            self._ranges[i][1] = new_hi

        self._draw()

    def _on_left_up(self, event):
        if self._drag_kind is not None:
            self._ranges.sort(key=lambda r: r[0])
            self._draw()
            self._notify()
        self._drag_kind = None
        self._drag_range_idx = -1
        self._drag_canvas = None
        self._low_canvas.config(cursor="tcross")
        self._high_canvas.config(cursor="tcross")

    def _on_motion(self, event):
        if self._drag_kind is not None:
            return
        axis = event.axis
        hit = self._hit_test(event.x, event.y, axis)
        if hit != self._hover_target:
            self._hover_target = hit
            canvas = self._canvas_for_axis(axis)
            if hit is None:
                canvas.config(cursor="tcross")
            elif hit[1] in ("left", "right"):
                canvas.config(cursor="sb_h_double_arrow")
            else:
                canvas.config(cursor="fleur")

    def _on_right_down(self, event):
        axis = event.axis
        hit = self._hit_test(event.x, event.y, axis)
        if hit is not None:
            i, _ = hit
            if 0 <= i < len(self._ranges):
                del self._ranges[i]
                self._draw()
                self._notify()

    # ── 按钮动作 ────────────────────────────────────────────────────

    def _add_range_default(self):
        existing = sorted(self._ranges, key=lambda r: r[0])
        if not existing:
            mid = (AXIS_MIN + AXIS_MAX) / 2.0
            lo = max(AXIS_MIN, mid - DEFAULT_RANGE_PCT / 2.0)
            hi = min(AXIS_MAX, mid + DEFAULT_RANGE_PCT / 2.0)
            self._ranges.append([lo, hi])
        else:
            gaps = []
            prev_hi = AXIS_MIN
            for lo, hi in existing:
                if lo - prev_hi >= DEFAULT_RANGE_PCT + 1:
                    gaps.append((prev_hi, lo, lo - prev_hi))
                prev_hi = max(prev_hi, hi)
            if AXIS_MAX - prev_hi >= DEFAULT_RANGE_PCT + 1:
                gaps.append((prev_hi, AXIS_MAX, AXIS_MAX - prev_hi))

            if gaps:
                gaps.sort(key=lambda g: -g[2])
                gap_start, gap_end, _ = gaps[0]
                center = (gap_start + gap_end) / 2.0
                lo = max(AXIS_MIN, center - DEFAULT_RANGE_PCT / 2.0)
                hi = min(AXIS_MAX, center + DEFAULT_RANGE_PCT / 2.0)
            else:
                lo = AXIS_MAX - DEFAULT_RANGE_PCT - 3.0
                hi = AXIS_MAX - 3.0
            self._ranges.append([lo, hi])

        self._ranges.sort(key=lambda r: r[0])
        self._draw()
        self._notify()

    def _clear_all(self):
        self._ranges.clear()
        self._draw()
        self._notify()

    # ── 回调 ────────────────────────────────────────────────────────

    def _notify(self):
        if self._on_change is not None:
            self._on_change(self.get_ranges())