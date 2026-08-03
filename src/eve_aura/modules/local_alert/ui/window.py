from .logging import log_message
from eve_aura.core.design import PRIMARY_BLUE
from eve_aura.utils.safe import safe_configure


def toggle_topmost(app):
    app.is_topmost = not app.is_topmost
    app.root.attributes("-topmost", app.is_topmost)
    if app.is_topmost:
        safe_configure(app.topmost_btn, text="置顶中", bg=PRIMARY_BLUE)
        log_message(app, "窗口已置顶")
    else:
        safe_configure(app.topmost_btn, text="置顶", bg="lightgray")
        log_message(app, "窗口已取消置顶")
