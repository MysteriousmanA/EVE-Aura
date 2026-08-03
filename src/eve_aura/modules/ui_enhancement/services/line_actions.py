# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, messagebox, colorchooser

from . import history
from . import overlays
from . import table_ops
from ..ui.line_select import LineSelectionWindow
from ..ui.line_edit import LineEditWindow
from eve_aura.utils.safe import safe_call


def add_new_line(view):
    history.save_operation_history(view, 'add_line', '添加新线条')
    current_width = view.width_var.get()
    current_color = view.line_color

    selector = LineSelectionWindow(view.window_root, current_width, current_color)
    line_data = selector.run()

    if line_data:
        line_data['note'] = f"线条{len(view.lines) + 1}"
        view.lines.append(line_data)
        overlays.show_line_on_screen(view, line_data, len(view.lines) - 1)
        view.save_lines_to_cache()
        view.update_lines_table()
        line_type = "水平" if line_data['type'] == 'horizontal' else "垂直"
        view.status_label.config(
            text=f"已添加第 {len(view.lines)} 条线 ({line_type})",
            foreground="green",
        )


def clear_all_lines(view):
    if not view.lines:
        messagebox.showinfo("提示", "没有可清除的线条")
        return
    history.save_operation_history(view, 'clear_all', f'清除全部 {len(view.lines)} 条线')

    if messagebox.askyesno("确认", f"确定要清除所有 {len(view.lines)} 条线吗？"):
        for overlay in view.overlay_windows[:]:
            safe_call(overlay.destroy)
        view.overlay_windows.clear()
        view.lines.clear()
        view.selected_line_index = None
        view.save_lines_to_cache()
        view.update_lines_table()
        view.status_label.config(text="已清除所有线条", foreground="red")


def delete_selected_line(view):
    if view.selected_line_index is None:
        selection = view.line_table.selection()
        if selection:
            view.selected_line_index = int(selection[0])
        else:
            messagebox.showinfo("提示", "请先选中一条线")
            return

    line = view.lines[view.selected_line_index]
    note = line.get('note', f'线条{view.selected_line_index+1}')

    if messagebox.askyesno("确认", f"确定要删除这条线吗？\n{note}"):
        history.save_operation_history(view, 'delete_line', f'删除线条：{note}')
        if view.selected_line_index < len(view.overlay_windows):
            safe_call(view.overlay_windows[view.selected_line_index].destroy)

        del view.lines[view.selected_line_index]
        if view.selected_line_index < len(view.overlay_windows):
            del view.overlay_windows[view.selected_line_index]

        if view.selected_line_index >= len(view.lines):
            view.selected_line_index = len(view.lines) - 1 if view.lines else None

        overlays.refresh_all_overlays(view)
        view.save_lines_to_cache()
        view.update_lines_table()
        view.status_label.config(text=f"已删除：{note}", foreground="red")


def modify_line(view):
    if view.selected_line_index is None:
        selection = view.line_table.selection()
        if selection:
            view.selected_line_index = int(selection[0])
        else:
            messagebox.showinfo("提示", "请先选中一条线")
            return

    index = view.selected_line_index
    if index is None or index < 0 or index >= len(view.lines):
        return

    line = view.lines[index]

    def apply_change(new_start, new_end):
        history.save_operation_history(view, "edit_line", f"修改线条{index+1}")
        line["start"] = new_start
        line["end"] = new_end
        view.save_lines_to_cache()
        view.update_lines_table()
        overlays.refresh_all_overlays(view)
        view.status_label.config(text="线条已更新", foreground="green")

    LineEditWindow(
        view.window_root,
        line,
        apply_change,
        screen_capture=view.screen_capture,
    )


def edit_line_note(view, index=None):
    if index is None:
        if view.selected_line_index is None:
            selection = view.line_table.selection()
            if selection:
                view.selected_line_index = int(selection[0])
            else:
                messagebox.showinfo("提示", "请先选中一条线")
                return
        index = view.selected_line_index

    line = view.lines[index]
    current_note = line.get('note', f'线条{index+1}')

    dialog = tk.Toplevel(view.window_root)
    dialog.title("编辑备注")
    dialog.geometry("300x150")
    dialog.attributes('-topmost', True)
    dialog.transient(view.root)

    ttk.Label(dialog, text="请输入备注").pack(pady=10)

    entry = ttk.Entry(dialog, width=40)
    entry.insert(0, current_note)
    entry.pack(pady=5, padx=20)
    entry.focus()

    def save_note():
        new_note = entry.get().strip()
        if new_note:
            history.save_operation_history(view, 'edit_note', f'编辑线条{index+1}备注')
            line['note'] = new_note
            view.save_lines_to_cache()
            view.update_lines_table()
            view.status_label.config(text=f"备注已更新：{new_note}", foreground="green")
        dialog.destroy()

    btn_frame = ttk.Frame(dialog)
    btn_frame.pack(pady=10)

    ttk.Button(btn_frame, text="保存", command=save_note, width=10).pack(side=tk.LEFT, padx=10)
    ttk.Button(btn_frame, text="取消", command=dialog.destroy, width=10).pack(side=tk.LEFT, padx=10)

    entry.bind('<Return>', lambda e: save_note())


def edit_line_width(view, index):
    line = view.lines[index]
    current_width = int(line.get('width', 2))

    dialog = tk.Toplevel(view.window_root)
    dialog.title("编辑粗细")
    dialog.geometry("260x140")
    dialog.attributes('-topmost', True)
    dialog.transient(view.root)

    ttk.Label(dialog, text="请输入粗细（1-20）").pack(pady=10)
    entry = ttk.Entry(dialog, width=10, justify="center")
    entry.insert(0, str(current_width))
    entry.pack(pady=5)
    entry.focus()

    def save_width():
        try:
            value = int(entry.get().strip())
        except ValueError:
            messagebox.showerror("错误", "请输入有效数字")
            return
        if value < 1 or value > 20:
            messagebox.showerror("错误", "粗细范围 1-20")
            return
        history.save_operation_history(view, 'edit_width', f'编辑线条{index+1}粗细')
        line['width'] = value
        view.save_lines_to_cache()
        view.update_lines_table()
        overlays.refresh_all_overlays(view)
        view.status_label.config(text=f"粗细已更新：{value}px", foreground="green")
        dialog.destroy()

    btn_frame = ttk.Frame(dialog)
    btn_frame.pack(pady=8)
    ttk.Button(btn_frame, text="保存", command=save_width, width=8).pack(side=tk.LEFT, padx=8)
    ttk.Button(btn_frame, text="取消", command=dialog.destroy, width=8).pack(side=tk.LEFT, padx=8)
    entry.bind('<Return>', lambda e: save_width())


def edit_line_color(view, index):
    line = view.lines[index]
    current_color = line.get('color', '#0088ff')
    color = colorchooser.askcolor(initialcolor=current_color, title="选择线条颜色")[1]
    if color:
        history.save_operation_history(view, 'edit_color', f'编辑线条{index+1}颜色')
        line['color'] = color
        view.save_lines_to_cache()
        view.update_lines_table()
        overlays.refresh_all_overlays(view)
        view.status_label.config(text=f"颜色已更新：{color}", foreground="green")


def choose_color(view):
    color = colorchooser.askcolor(
        initialcolor=view.line_color,
        title="选择线条颜色",
    )[1]

    if color:
        view.line_color = color
        view.color_btn.config(bg=color)
        view.color_label.config(text=color)


def choose_selected_color(view):
    color = colorchooser.askcolor(
        initialcolor=view.selected_color,
        title="选择选中颜色",
    )[1]

    if color:
        view.selected_color = color
        view.selected_color_btn.config(bg=color)
        view.selected_color_label.config(text=color)
        if view.selected_line_index is not None:
            overlays.refresh_all_overlays(view)
