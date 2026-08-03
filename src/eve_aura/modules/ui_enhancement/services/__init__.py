# -*- coding: utf-8 -*-
from .history import save_operation_history, undo_last_operation
from .overlays import show_line_on_screen, refresh_all_overlays, toggle_visibility
from .table_ops import (
    update_lines_table,
    on_table_select,
    clear_selection,
    on_table_double_click,
    select_line,
    delayed_refresh,
    on_drag_start,
    on_drag_motion,
    on_drag_drop,
)
from .line_actions import (
    add_new_line,
    clear_all_lines,
    delete_selected_line,
    modify_line,
    edit_line_note,
    edit_line_width,
    edit_line_color,
    choose_color,
    choose_selected_color,
)

__all__ = [
    "save_operation_history",
    "undo_last_operation",
    "show_line_on_screen",
    "refresh_all_overlays",
    "toggle_visibility",
    "update_lines_table",
    "on_table_select",
    "clear_selection",
    "on_table_double_click",
    "select_line",
    "delayed_refresh",
    "on_drag_start",
    "on_drag_motion",
    "on_drag_drop",
    "add_new_line",
    "clear_all_lines",
    "delete_selected_line",
    "modify_line",
    "edit_line_note",
    "edit_line_width",
    "edit_line_color",
    "choose_color",
    "choose_selected_color",
]
