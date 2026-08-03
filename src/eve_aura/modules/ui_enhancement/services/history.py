# -*- coding: utf-8 -*-
import copy
from tkinter import messagebox


def save_operation_history(view, operation_type, description):
    """保存操作历史"""
    history_entry = {
        "type": operation_type,
        "description": description,
        "lines_snapshot": copy.deepcopy(view.lines),
        "selected_index": view.selected_line_index,
    }
    view.operation_history.append(history_entry)
    if len(view.operation_history) > view.max_history:
        view.operation_history.pop(0)


def undo_last_operation(view):
    """撤销上一次操作"""
    if not view.operation_history:
        messagebox.showinfo("提示", "没有可撤销的操作")
        return
    last_op = view.operation_history.pop()
    view.lines = copy.deepcopy(last_op["lines_snapshot"])
    view.selected_line_index = last_op["selected_index"]
    view.refresh_all_overlays()
    view.update_lines_table()
    view.save_lines_to_cache()
    view.status_label.config(
        text=f"撤销：{last_op['description']}",
        foreground="orange",
    )
