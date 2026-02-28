from datetime import datetime, timedelta

from common.config import SLOT_END_HOUR, SLOT_INTERVAL_MINUTES, SLOT_START_HOUR


def generate_slots() -> list[str]:
    base = datetime(2000, 1, 1, SLOT_START_HOUR, 0)
    end = datetime(2000, 1, 1, SLOT_END_HOUR, 0)
    slots: list[str] = []
    current = base
    while current < end:
        slots.append(current.strftime("%H:%M"))
        current += timedelta(minutes=SLOT_INTERVAL_MINUTES)
    return slots
