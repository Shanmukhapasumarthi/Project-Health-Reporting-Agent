"""
models.py
---------
Every dataclass used across the agent, in one place. core/ and reports/
modules import from here rather than declaring their own copies.
"""

from __future__ import annotations
import datetime as dt
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Task:
    name: Optional[str]
    phase: Optional[str]
    status: Optional[str]
    pct_complete: Optional[float]
    start_date: Optional[dt.datetime]
    end_date: Optional[dt.datetime]
    schedule_health: Optional[str]
    is_critical: bool
    on_hold: bool
    status_comment: Optional[str]
    comments: Optional[str]
    owner: Optional[str]


@dataclass
class ProjectData:
    file_name: str
    project_name: Optional[str]
    project_manager: Optional[str]
    start_date: Optional[dt.datetime]
    end_date: Optional[dt.datetime]
    today: Optional[dt.datetime]
    pct_complete: Optional[float]
    schedule_health: Optional[str]
    at_risk: Optional[str]
    project_stage: Optional[str]
    project_status: Optional[str]
    duration_days: Optional[float]
    status_counts: dict = field(default_factory=dict)
    tasks: list = field(default_factory=list)
    standalone_comments: list = field(default_factory=list)
    missing_fields: list = field(default_factory=list)


@dataclass
class Signal:
    name: str
    score: float          # 0-100, higher = worse
    weight: float          # 0-1, normalized so all signals sum to 1.0
    available: bool
    evidence: str


@dataclass
class RAGResult:
    status: str
    score: float
    signals: list
    overdue_critical: list
    overdue_any: list
    hard_trigger: str = ""
