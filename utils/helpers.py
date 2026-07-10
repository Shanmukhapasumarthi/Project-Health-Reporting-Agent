"""
helpers.py
----------
Small, generic, dependency-free helper functions used across the codebase.
Nothing Excel-specific lives here — that belongs in core/excel_reader.py.
"""

from __future__ import annotations
import datetime as dt
from typing import Optional


def safe_div(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Division that returns `default` instead of raising on a zero denominator."""
    try:
        if denominator == 0:
            return default
        return numerator / denominator
    except (TypeError, ZeroDivisionError):
        return default


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def format_pct(value: Optional[float], decimals: int = 0) -> str:
    if value is None:
        return "n/a"
    return f"{value:.{decimals}f}%"


def format_date(value: Optional[dt.datetime], fmt: str = "%d %b %Y") -> str:
    if value is None:
        return "n/a"
    return value.strftime(fmt)


def days_between(start: Optional[dt.datetime], end: Optional[dt.datetime]) -> Optional[int]:
    if start is None or end is None:
        return None
    return (end - start).days
