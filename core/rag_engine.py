"""
rag_engine.py
-------------
Combines weighted signals into a single 0-100 risk score and maps it to a
RAG status using the thresholds in config.py.

A project is force-escalated to RED regardless of composite score if a
"hard trigger" is present (see config.MIN_OVERDUE_CRITICAL_FOR_HARD_RED) —
leadership should never see a project mathematically averaged into Green
when a hard red flag is sitting in the data.
"""

from __future__ import annotations

from config import config as cfg
from config.constants import GREEN, AMBER, RED
from models.models import RAGResult
from utils.logger import get_logger
from core.signals import compute_signals

log = get_logger("rag_engine")


def classify(score: float) -> str:
    for status, (low, high) in cfg.RAG_THRESHOLDS.items():
        if low <= score <= high:
            return status
    return RED  # fail safe: an out-of-range score is treated as the worst case


def evaluate(project_data) -> RAGResult:
    signals, overdue_critical, overdue_any = compute_signals(project_data)
    composite = sum(s.score * s.weight for s in signals)
    status = classify(composite)

    hard_trigger = ""
    if project_data.schedule_health and project_data.schedule_health.strip().lower() == "red":
        if status != RED:
            log.info(f"'{project_data.project_name}': hard-trigger escalation to RED (source Schedule Health).")
        status = RED
        hard_trigger = "Source Schedule Health flag is already RED."
    if len(overdue_critical) >= cfg.MIN_OVERDUE_CRITICAL_FOR_HARD_RED:
        if status != RED:
            log.info(f"'{project_data.project_name}': hard-trigger escalation to RED (overdue critical tasks).")
        status = RED
        hard_trigger = (hard_trigger + " " if hard_trigger else "") + \
            f"{len(overdue_critical)} critical-path tasks are overdue."

    return RAGResult(
        status=status,
        score=round(composite, 1),
        signals=signals,
        overdue_critical=overdue_critical,
        overdue_any=overdue_any,
        hard_trigger=hard_trigger.strip(),
    )
