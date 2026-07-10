"""
phase_analysis.py
------------------
Breaks a single project's tasks down by Phase/Milestone (e.g. UAT, Go Live,
Migration) so downstream trend analysis can spot things like "most delays
are concentrated in UAT" rather than just reporting per-project colors.

Portfolio-wide phase aggregation (across many projects) lives in
reports/portfolio_analyzer.py — this module only looks at one project.
"""

from __future__ import annotations
import datetime as dt
from collections import defaultdict

from utils.helpers import safe_div


def phase_health(project_data) -> dict:
    """Returns {phase_name: {total, completed, overdue, avg_pct_complete}}"""
    today = project_data.today or dt.datetime.utcnow()
    buckets = defaultdict(lambda: {"total": 0, "completed": 0, "overdue": 0, "pct_sum": 0.0, "pct_n": 0})
    for t in project_data.tasks:
        phase = t.phase or "Unclassified"
        b = buckets[phase]
        b["total"] += 1
        if (t.status or "").lower() == "completed":
            b["completed"] += 1
        if t.end_date and t.end_date < today and (t.status or "").lower() not in ("completed", "not applicable"):
            b["overdue"] += 1
        if t.pct_complete is not None:
            b["pct_sum"] += t.pct_complete
            b["pct_n"] += 1
    out = {}
    for phase, b in buckets.items():
        out[phase] = {
            "total": b["total"],
            "completed": b["completed"],
            "overdue": b["overdue"],
            "avg_pct_complete": round(safe_div(b["pct_sum"], b["pct_n"]), 1) if b["pct_n"] else None,
        }
    return out
