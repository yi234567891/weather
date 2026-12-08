from __future__ import annotations

from datetime import datetime


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(value, upper))

