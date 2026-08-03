from __future__ import annotations

from contextlib import suppress
from typing import Any, Callable


def safe_call(func: Callable[..., Any] | None, *args: Any, **kwargs: Any) -> Any:
    if func is None:
        return None
    with suppress(Exception):
        return func(*args, **kwargs)
    return None


def safe_configure(widget: Any, **kwargs: Any) -> None:
    if widget is None:
        return
    with suppress(Exception):
        widget.configure(**kwargs)
