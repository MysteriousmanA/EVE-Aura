# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

from .config import CycleGroup


def ordered_clients(group: CycleGroup, available_titles: set[str]) -> list[str]:
    return [title for _, title in sorted(group.clients_order.items()) if title in available_titles]


def next_client(
    group: CycleGroup,
    available_titles: set[str],
    active_title: str | None,
    backwards: bool = False,
) -> str | None:
    clients = ordered_clients(group, available_titles)
    if not clients:
        return None
    if active_title not in clients:
        return clients[-1] if backwards else clients[0]
    delta = -1 if backwards else 1
    return clients[(clients.index(active_title) + delta) % len(clients)]
