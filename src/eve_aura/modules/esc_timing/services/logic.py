# -*- coding: utf-8 -*-
from datetime import datetime, timedelta


def get_default_delta_days(esc_type: str) -> int:
    esc_type = (esc_type or "").strip()
    if esc_type in {"三无畏", "护盾母星"}:
        return 2
    return 0


def calculate_expiry(month, day, hour, minute, delta_days, delta_hours, delta_minutes):
    base = datetime.now().replace(
        month=month, day=day, hour=hour, minute=minute, second=0, microsecond=0
    )
    return base + timedelta(days=delta_days, hours=delta_hours, minutes=delta_minutes)
