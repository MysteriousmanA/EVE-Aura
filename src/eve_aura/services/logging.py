"""Unified logging service for EVE-Aura.

Provides a single logging interface that outputs to:
- In-memory buffer (for display in UI log panels)
- stdout (for console/debug)

Modules receive a LogService instance and call its methods instead of
print() or custom log_message().
"""

from __future__ import annotations

import logging
import sys
from collections import deque
from typing import Deque, List


class LogBuffer(logging.Handler):
    """Handler that keeps recent log records in memory for UI display."""

    def __init__(self, capacity: int = 2000):
        super().__init__()
        self._buffer: Deque[str] = deque(maxlen=capacity)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            self._buffer.append(msg)
        except Exception:
            self.handleError(record)


class LogService:
    """Central logging service.

    Usage in modules:
        self.log = log_service.get_logger("ModuleName")
        self.log.info("Something happened")
        self.log.warning("Heads up")
        self.log.error("Problem: %s", error_detail)
    """

    def __init__(self, level: int = logging.DEBUG):
        self._logger = logging.getLogger("eve_aura")
        self._logger.setLevel(level)
        self._logger.handlers.clear()

        fmt = logging.Formatter(
            "[%(asctime)s] %(levelname)-7s [%(name)s] %(message)s",
            datefmt="%H:%M:%S",
        )

        console = logging.StreamHandler(sys.stdout)
        console.setLevel(logging.INFO)
        console.setFormatter(fmt)
        self._logger.addHandler(console)

        self._buffer = LogBuffer(capacity=2000)
        self._buffer.setLevel(logging.DEBUG)
        self._buffer.setFormatter(fmt)
        self._logger.addHandler(self._buffer)

    def get_logger(self, name: str) -> logging.Logger:
        """Return a child logger for a specific module."""
        return self._logger.getChild(name)