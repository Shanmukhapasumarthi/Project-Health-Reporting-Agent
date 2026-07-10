"""
signals.py
----------
Turns raw ProjectData into the 5 scored signals defined in the RAG
methodology (see rag_methodology.md). All weights, thresholds, and keyword
lists come from config.py — nothing here is hardcoded.
"""

from __future__ import annotations
import datetime as dt

from config import config as cfg
from models.models import Signal
from utils.helpers import clamp, safe_div
from utils.logger import get_logger

log = get_logger("signals")


def _schedule_health_signal(p) -> Signal:
    if p.schedule_health:
        score = cfg.SCHEDULE_HEALTH_SCORE_MAP.get(
            p.schedule_health.strip().lower(), cfg.SCHEDULE_HEALTH_DEFAULT_SCORE
        )
        return Signal(
            "Schedule Health (Smartsheet rollup)", score, cfg.SIGNAL_WEIGHTS["schedule_health"], True,
            f"Project-level Schedule Health flag = '{p.schedule_health}'.",
        )
    log.warning(f"'{p.file_name}': Schedule Health signal falling back to neutral default.")
    return Signal(
        "Schedule Health (Smartsheet rollup)", cfg.SCHEDULE_HEALTH_DEFAULT_SCORE,
        cfg.SIGNAL_WEIGHTS["schedule_health"], False,
        "Schedule Health field missing in source file; assumed neutral.",
    )


def compute_progress_gap(p):
    """Returns the signed progress gap (positive = behind plan, negative =
    ahead of plan) in percentage points, or None if it can't be computed.
    Shared by the Progress vs. Time signal and by portfolio_analyzer, which
    needs the *signed* value — the signal's 0-100 risk score alone loses
    the sign once it's clamped.
    """
    if not (p.start_date and p.end_date and p.pct_complete is not None):
        return None
    total_days = (p.end_date - p.start_date).days
    if total_days <= 0:
        return None
    today = p.today or dt.datetime.utcnow()
    elapsed_days = (today - p.start_date).days
    expected_pct = clamp(safe_div(elapsed_days, total_days) * 100, 0.0, 100.0)
    return expected_pct - p.pct_complete


def _progress_vs_time_signal(p) -> Signal:
    weight = cfg.SIGNAL_WEIGHTS["progress_vs_time"]
    if not (p.start_date and p.end_date and p.pct_complete is not None):
        return Signal("Progress vs. Time Elapsed", cfg.PROGRESS_DEFAULT_SCORE, weight, False,
                       "Start/End date or % Complete missing; cannot compute expected progress.")
    total_days = (p.end_date - p.start_date).days
    if total_days <= 0:
        return Signal("Progress vs. Time Elapsed", cfg.PROGRESS_DEFAULT_SCORE, weight, False,
                       "Invalid project duration in source file.")
    today = p.today or dt.datetime.utcnow()
    elapsed_days = (today - p.start_date).days
    expected_pct = clamp(safe_div(elapsed_days, total_days) * 100, 0.0, 100.0)
    gap = compute_progress_gap(p)
    score = clamp(gap * cfg.PROGRESS_GAP_TO_RISK_MULTIPLIER, 0.0, 100.0)
    evidence = (
        f"{elapsed_days} of {total_days} days elapsed ({expected_pct:.0f}% of timeline), "
        f"but only {p.pct_complete:.0f}% of work is complete "
        f"({'behind' if gap > 0 else 'ahead of'} plan by {abs(gap):.0f} points)."
    )
    return Signal("Progress vs. Time Elapsed", score, weight, True, evidence)


def _risk_flag_signal(p) -> Signal:
    weight = cfg.SIGNAL_WEIGHTS["at_risk_rating"]
    on_hold_tasks = sum(1 for t in p.tasks if t.on_hold)
    if p.at_risk:
        base = cfg.AT_RISK_SCORE_MAP.get(p.at_risk.strip().lower(), cfg.AT_RISK_DEFAULT_SCORE)
        available = True
        ev = f"Leadership 'At Risk' rating = '{p.at_risk}'."
    else:
        base = cfg.AT_RISK_DEFAULT_SCORE
        available = False
        ev = "'At Risk' rating not present in source file."
    if on_hold_tasks:
        base = min(cfg.ON_HOLD_RISK_CAP, base + on_hold_tasks * cfg.ON_HOLD_RISK_PER_TASK)
        ev += f" {on_hold_tasks} task(s) currently On Hold."
        available = True
    return Signal("At-Risk Rating / On-Hold Tasks", base, weight, available, ev)


def _blockers_signal(p):
    weight = cfg.SIGNAL_WEIGHTS["blockers"]
    today = p.today or dt.datetime.utcnow()
    overdue_critical = [
        t for t in p.tasks
        if t.is_critical and t.end_date and t.end_date < today
        and (t.status or "").lower() not in ("completed", "not applicable")
    ]
    overdue_any = [
        t for t in p.tasks
        if t.end_date and t.end_date < today
        and (t.status or "").lower() not in ("completed", "not applicable")
    ]
    negative_comments = 0
    total_comments = 0
    for c in p.standalone_comments:
        total_comments += 1
        if any(k in c["text"].lower() for k in cfg.NEGATIVE_KEYWORDS):
            negative_comments += 1
    for t in p.tasks:
        for txt in (t.status_comment, t.comments):
            if txt:
                total_comments += 1
                if any(k in txt.lower() for k in cfg.NEGATIVE_KEYWORDS):
                    negative_comments += 1

    score = 0.0
    score += min(cfg.MAX_RISK_FROM_OVERDUE_CRITICAL, len(overdue_critical) * cfg.RISK_PER_OVERDUE_CRITICAL_TASK)
    score += min(cfg.MAX_RISK_FROM_OVERDUE_OTHER,
                 max(0, len(overdue_any) - len(overdue_critical)) * cfg.RISK_PER_OVERDUE_OTHER_TASK)
    score += min(cfg.MAX_RISK_FROM_COMMENTS, negative_comments * cfg.RISK_PER_NEGATIVE_COMMENT)
    score = min(100, score)

    ev_parts = []
    if overdue_critical:
        ev_parts.append(f"{len(overdue_critical)} critical-path task(s) overdue")
    if overdue_any:
        ev_parts.append(f"{len(overdue_any)} task(s) past end date and not complete")
    if negative_comments:
        ev_parts.append(f"{negative_comments} comment(s) flag pending/blocked items")
    evidence = "; ".join(ev_parts) if ev_parts else "No overdue critical tasks or blocker comments detected."

    signal = Signal("Blockers (overdue critical tasks + flagged comments)", score, weight, True, evidence)
    return signal, overdue_critical, overdue_any


def _sentiment_signal(p) -> Signal:
    weight = cfg.SIGNAL_WEIGHTS["sentiment"]
    texts = [c["text"] for c in p.standalone_comments]
    for t in p.tasks:
        if t.status_comment:
            texts.append(t.status_comment)
    if not texts:
        return Signal("Stakeholder Sentiment (comment text)", cfg.SENTIMENT_DEFAULT_SCORE, weight, False,
                       "No stakeholder/status comments found in source file; assumed neutral-low risk.")
    neg = sum(1 for txt in texts if any(k in txt.lower() for k in cfg.NEGATIVE_KEYWORDS))
    pos = sum(1 for txt in texts if any(k in txt.lower() for k in cfg.POSITIVE_KEYWORDS))
    ratio = safe_div(neg, len(texts))
    score = clamp(ratio * cfg.SENTIMENT_RATIO_MULTIPLIER - pos * cfg.SENTIMENT_POSITIVE_DISCOUNT_PER_HIT, 0, 100)
    evidence = (f"{neg} of {len(texts)} stakeholder comments contain negative/at-risk language "
                f"(e.g. pending, delay, escalation).")
    return Signal("Stakeholder Sentiment (comment text)", score, weight, True, evidence)


def compute_signals(p):
    """Returns (list_of_signals, overdue_critical_tasks, overdue_any_tasks)."""
    signals = [
        _schedule_health_signal(p),
        _progress_vs_time_signal(p),
        _risk_flag_signal(p),
    ]
    blockers_signal, overdue_critical, overdue_any = _blockers_signal(p)
    signals.append(blockers_signal)
    signals.append(_sentiment_signal(p))

    # Weights already come from config summing to 1.0 across all 5 signals
    # (budget's intended weight was never allocated here — see config.py).
    total_weight = sum(s.weight for s in signals)
    if total_weight > 0:
        for s in signals:
            s.weight = s.weight / total_weight

    return signals, overdue_critical, overdue_any
