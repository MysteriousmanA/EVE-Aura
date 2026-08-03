# -*- coding: utf-8 -*-
from tkinter import messagebox
from eve_aura.utils.safe import safe_call


def update_lines_table(view):
    for item in view.line_table.get_children():
        view.line_table.delete(item)

    if not view.lines:
        view.status_label.config(text="暂无线条", foreground="gray")
        return

    for i, line in enumerate(view.lines):
        x1, y1 = line['start']
        x2, y2 = line['end']
        line_type = "水平" if line['type'] == 'horizontal' else "垂直"
        width = line.get('width', 2)
        color = line.get('color', '#0088ff')
        note = line.get('note', f'线条{i+1}')
        coords = f"({x1},{y1})→({x2},{y2})"

        view.line_table.insert("", "end", iid=str(i), values=(
            i + 1,
            line_type,
            f"{width}px",
            color,
            note,
            coords,
        ))

    if view.selected_line_index is not None and view.selected_line_index < len(view.lines):
        view.line_table.selection_set(str(view.selected_line_index))
        view.line_table.focus(str(view.selected_line_index))
    else:
        view.line_table.selection_remove(view.line_table.selection())


def on_table_select(view, event):
    selection = view.line_table.selection()
    if selection:
        index = safe_call(int, selection[0])
        if index is not None:
            view.select_line(index)


def clear_selection(view):
    view.selected_line_index = None
    view.line_table.selection_remove(view.line_table.selection())
    view.refresh_all_overlays()
    view.update_lines_table()
    view.status_label.config(text="已取消选中", foreground="gray")


def on_table_double_click(view, event):
    region = view.line_table.identify("region", event.x, event.y)
    if region != "cell":
        return

    row_id = view.line_table.identify_row(event.y)
    col_id = view.line_table.identify_column(event.x)
    if not row_id:
        return

    try:
        index = int(row_id)
    except ValueError:
        return

    if index < 0 or index >= len(view.lines):
        return

    if col_id == "#3":
        view.edit_line_width(index)
    elif col_id == "#4":
        view.edit_line_color(index)
    elif col_id == "#5":
        view.edit_line_note(index)


def select_line(view, index):
    if index < 0 or index >= len(view.lines):
        return
    if view.selected_line_index == index:
        return
    view.selected_line_index = index
    view.window_root.after(50, view._delayed_refresh)
    line = view.lines[index]
    note = line.get('note', f'线条{index+1}')
    view.status_label.config(text=f"已选中：{note}", foreground="blue")


def delayed_refresh(view):
    try:
        view.update_lines_table()
        view.refresh_all_overlays()
    except Exception as e:
        print(f"延迟刷新失败: {e}")


def on_drag_start(view, event):
    item = view.line_table.identify_row(event.y)
    if item:
        view._drag_item = item
    else:
        view._drag_item = None


def on_drag_motion(view, event):
    if not getattr(view, "_drag_item", None):
        return
    view.line_table.configure(cursor="sb_v_double_arrow")
    target = view.line_table.identify_row(event.y)
    if getattr(view, "_drag_hover", None) and view._drag_hover != target:
        safe_call(view.line_table.item, view._drag_hover, tags=())
        view._drag_hover = None
    if target and target != view._drag_item:
        view.line_table.item(target, tags=("drop_target",))
        view._drag_hover = target


def on_drag_drop(view, event):
    view.line_table.configure(cursor="")
    if not getattr(view, "_drag_item", None):
        return
    target = view.line_table.identify_row(event.y)
    if not target or target == view._drag_item:
        if getattr(view, "_drag_hover", None):
            view.line_table.item(view._drag_hover, tags=())
            view._drag_hover = None
        view._drag_item = None
        return
    try:
        src = int(view._drag_item)
        dst = int(target)
    except ValueError:
        if getattr(view, "_drag_hover", None):
            view.line_table.item(view._drag_hover, tags=())
            view._drag_hover = None
        view._drag_item = None
        return
    if src < 0 or dst < 0 or src >= len(view.lines) or dst >= len(view.lines):
        if getattr(view, "_drag_hover", None):
            view.line_table.item(view._drag_hover, tags=())
            view._drag_hover = None
        view._drag_item = None
        return
    line = view.lines.pop(src)
    view.lines.insert(dst, line)
    view.selected_line_index = dst
    view.save_lines_to_cache()
    view.update_lines_table()
    view.refresh_all_overlays()
    view.status_label.config(text="已调整顺序", foreground="green")
    if getattr(view, "_drag_hover", None):
        view.line_table.item(view._drag_hover, tags=())
        view._drag_hover = None
    view._drag_item = None
