"""Immediate count transitions for the rat-helper numeric detector."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CountUpdate:
    valid: bool
    observed_count: int | None
    confirmed_count: int | None
    changed: bool = False
    decreased: bool = False
    previous_count: int | None = None

    @property
    def decrease_by(self) -> int:
        if not self.decreased or self.previous_count is None:
            return 0
        return self.previous_count - int(self.confirmed_count or 0)


class CountDropTracker:
    """Confirm repeated observations and report each downward transition once."""

    def __init__(
        self,
        expected_count: int,
    ) -> None:
        self.expected_count = max(1, int(expected_count))
        self.confirmed_count: int | None = None

    def reset(self, expected_count: int | None = None) -> None:
        if expected_count is not None:
            self.expected_count = max(1, int(expected_count))
        self.confirmed_count = None

    def observe(self, count: int | None, *, valid: bool = True) -> CountUpdate:
        if not valid or count is None:
            return CountUpdate(False, count, self.confirmed_count)

        observed = int(count)
        if observed < 0 or observed > self.expected_count:
            return CountUpdate(False, observed, self.confirmed_count)

        if observed == self.confirmed_count:
            return CountUpdate(True, observed, self.confirmed_count)

        previous = self.confirmed_count
        self.confirmed_count = observed
        return CountUpdate(
            True,
            observed,
            self.confirmed_count,
            changed=True,
            decreased=(
                previous is not None
                and observed < previous
                and observed < self.expected_count
            ),
            previous_count=previous,
        )
