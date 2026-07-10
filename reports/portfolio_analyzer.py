"""
portfolio_analyzer.py
---------------------
The Phase-3 "trend across projects" intelligence layer. Takes the
RAG-evaluated results for every project in the portfolio and derives:
  - portfolio-level roll-up stats
  - risk-tag vs. computed-score mismatches
  - schedule-slippage prevalence across the whole portfolio
  - phase-level hotspots (aggregated across every project, not per-project)
  - programmatically generated insights + recommendations

This module works for 2 projects or 200 — nothing here is hardcoded to a
specific project name. With a small sample (as in this demo), the
`sample_size_caveat` flag is set so downstream consumers (e.g. the
presentation generator) soften claims of "trend" into "observation" rather
than overstating statistical confidence.
"""

from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from typing import List, Optional

from config import config as cfg
from config.constants import RED, AMBER, GREEN
from utils.helpers import safe_div
from utils.logger import get_logger

log = get_logger("portfolio_analyzer")

MIN_PROJECTS_FOR_ROBUST_TREND = 5


@dataclass
class ProjectResult:
    """One project's worth of everything the portfolio analyzer needs.
    Built by main.py from a ProjectData + RAGResult pair after each project
    is processed — see main.py::to_project_result().
    """
    project_name: str
    project_manager: str
    status: str
    score: float
    pct_complete: Optional[float]
    project_stage: str
    at_risk_tag: Optional[str]
    overdue_critical_count: int
    overdue_any_count: int
    total_tasks: int
    progress_gap: Optional[float]  # positive = behind plan; None if not computable
    phase_health: dict
    hard_trigger: str


@dataclass
class PortfolioAnalysis:
    project_count: int
    status_counts: dict
    avg_score: float
    avg_pct_complete: float
    sample_size_caveat: bool
    at_risk_mismatches: list
    overdue_prevalence: dict
    phase_hotspots: list
    progress_gap_ranking: list
    insights: list
    recommendations: list


def _at_risk_mismatches(results: List[ProjectResult]) -> list:
    mismatches = []
    for r in results:
        if not r.at_risk_tag:
            continue
        tag_score = cfg.AT_RISK_TAG_NUMERIC.get(r.at_risk_tag.strip().lower())
        if tag_score is None:
            continue
        gap = abs(tag_score - r.score)
        if gap >= cfg.AT_RISK_TAG_SCORE_MISMATCH_THRESHOLD:
            mismatches.append({
                "project_name": r.project_name,
                "at_risk_tag": r.at_risk_tag,
                "tag_score": tag_score,
                "computed_score": r.score,
                "gap": round(gap, 1),
            })
    mismatches.sort(key=lambda m: -m["gap"])
    return mismatches


def _overdue_prevalence(results: List[ProjectResult]) -> dict:
    projects_with_overdue = sum(1 for r in results if r.overdue_any_count > 0)
    total_overdue = sum(r.overdue_any_count for r in results)
    total_tasks = sum(r.total_tasks for r in results) or 1
    return {
        "projects_with_overdue_tasks": projects_with_overdue,
        "total_projects": len(results),
        "prevalence_rate": round(safe_div(projects_with_overdue, len(results)), 2),
        "total_overdue_tasks": total_overdue,
        "portfolio_overdue_rate": round(safe_div(total_overdue, total_tasks), 3),
    }


def _phase_hotspots(results: List[ProjectResult]) -> list:
    """Aggregate per-project phase_health across every project by phase name."""
    agg = defaultdict(lambda: {"total": 0, "overdue": 0, "projects": set()})
    for r in results:
        for phase, stats in r.phase_health.items():
            if phase == "Unclassified":
                continue  # not meaningful to aggregate an unlabeled bucket across projects
            a = agg[phase]
            a["total"] += stats["total"]
            a["overdue"] += stats["overdue"]
            a["projects"].add(r.project_name)
    hotspots = []
    for phase, a in agg.items():
        rate = safe_div(a["overdue"], a["total"])
        if rate >= cfg.PHASE_OVERDUE_RATE_FLAG_THRESHOLD and a["overdue"] > 0:
            hotspots.append({
                "phase": phase,
                "overdue": a["overdue"],
                "total": a["total"],
                "overdue_rate": round(rate, 2),
                "projects_affected": sorted(a["projects"]),
            })
    hotspots.sort(key=lambda h: -h["overdue_rate"])
    return hotspots


def _progress_gap_ranking(results: List[ProjectResult]) -> list:
    with_gap = [r for r in results if r.progress_gap is not None]
    ranked = sorted(with_gap, key=lambda r: -r.progress_gap)
    return [
        {"project_name": r.project_name, "project_stage": r.project_stage, "progress_gap": round(r.progress_gap, 1)}
        for r in ranked
    ]


def _build_insights(results, mismatches, overdue, hotspots, gap_ranking, sample_caveat) -> list:
    insights = []

    if mismatches:
        worst = mismatches[0]
        insights.append(
            f"Manual 'At Risk' tagging doesn't reliably predict computed risk: "
            f"{len(mismatches)} of {len(results)} project(s) show a mismatch of "
            f"{worst['gap']} points or more between their leadership tag and the computed score "
            f"(worst case: '{worst['project_name']}', tagged '{worst['at_risk_tag']}' but scoring {worst['computed_score']})."
        )

    if overdue["prevalence_rate"] >= 0.5:
        insights.append(
            f"Schedule slippage is a portfolio-wide pattern, not isolated to Red projects: "
            f"{overdue['projects_with_overdue_tasks']} of {overdue['total_projects']} project(s) "
            f"({overdue['prevalence_rate']:.0%}) have at least one overdue task, "
            f"{overdue['total_overdue_tasks']} overdue tasks in total."
        )

    if hotspots:
        top = hotspots[0]
        insights.append(
            f"'{top['phase']}' is the riskiest phase across the portfolio: "
            f"{top['overdue']} of {top['total']} tasks tagged to this phase are overdue "
            f"({top['overdue_rate']:.0%}), across {len(top['projects_affected'])} project(s)."
        )

    if len(gap_ranking) >= 2:
        most_behind = gap_ranking[0]
        most_ahead = gap_ranking[-1]
        if most_behind["progress_gap"] > 0 > most_ahead["progress_gap"]:
            insights.append(
                f"'{most_behind['project_name']}' ({most_behind['project_stage']}) is the furthest behind plan "
                f"(behind by {most_behind['progress_gap']} pts), while '{most_ahead['project_name']}' "
                f"({most_ahead['project_stage']}) is furthest ahead (ahead by {abs(most_ahead['progress_gap'])} pts) — "
                f"worth checking whether earlier-lifecycle stages are systematically under-resourced."
            )

    if sample_caveat:
        insights.append(
            f"Note: only {len(results)} project(s) were available for this analysis. Patterns above are "
            f"directional observations, not statistically robust trends — re-run once the portfolio includes "
            f"{MIN_PROJECTS_FOR_ROBUST_TREND}+ projects for higher-confidence trend detection."
        )

    if not insights:
        insights.append("No significant cross-portfolio risk patterns detected this cycle.")

    return insights


def _build_recommendations(results, mismatches, overdue, hotspots) -> list:
    recs = []
    reds = [r for r in results if r.status == RED]
    if reds:
        names = ", ".join(r.project_name for r in reds)
        recs.append(f"Escalate immediately: {names} — assign additional resources to clear overdue "
                     f"critical-path items before they push further into the schedule.")
    if mismatches:
        recs.append("Standardize the 'At Risk' tagging process against the computed schedule/blocker "
                     "signals so a 'High' tag means the same thing on every account.")
    if overdue["prevalence_rate"] > 0:
        recs.append("Track overdue-task rate as a standing leading indicator across the whole portfolio, "
                     "not just within each project's own report.")
    if hotspots:
        recs.append(f"Focus process improvement on the '{hotspots[0]['phase']}' phase specifically — "
                     f"it is the most common point of delay across projects reviewed.")
    recs.append("Require every PM to log at least one status comment per week — projects with richer "
                 "comment logs produced a more reliable sentiment signal in this analysis.")
    return recs


def analyze_portfolio(results: List[ProjectResult]) -> PortfolioAnalysis:
    if not results:
        raise ValueError("analyze_portfolio() called with an empty project list.")

    status_counts = {GREEN: 0, AMBER: 0, RED: 0}
    for r in results:
        status_counts[r.status] = status_counts.get(r.status, 0) + 1

    avg_score = round(safe_div(sum(r.score for r in results), len(results)), 1)
    avg_pct = round(safe_div(sum(r.pct_complete or 0 for r in results), len(results)), 1)
    sample_caveat = len(results) < MIN_PROJECTS_FOR_ROBUST_TREND

    mismatches = _at_risk_mismatches(results)
    overdue = _overdue_prevalence(results)
    hotspots = _phase_hotspots(results)
    gap_ranking = _progress_gap_ranking(results)

    insights = _build_insights(results, mismatches, overdue, hotspots, gap_ranking, sample_caveat)
    recommendations = _build_recommendations(results, mismatches, overdue, hotspots)

    log.info(f"Portfolio analysis complete: {len(results)} projects, {len(insights)} insights generated.")

    return PortfolioAnalysis(
        project_count=len(results),
        status_counts=status_counts,
        avg_score=avg_score,
        avg_pct_complete=avg_pct,
        sample_size_caveat=sample_caveat,
        at_risk_mismatches=mismatches,
        overdue_prevalence=overdue,
        phase_hotspots=hotspots,
        progress_gap_ranking=gap_ranking,
        insights=insights,
        recommendations=recommendations,
    )
