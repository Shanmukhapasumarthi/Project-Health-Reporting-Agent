"""
report_generator.py
--------------------
Renders a single project's RAG result + explanation into a leadership-ready
weekly markdown report.

Structurally split in two, per review feedback:
  - build_report_data()  -> plain dict of everything the report needs
  - render_markdown()    -> pure templating over that dict
This keeps business logic (what goes in the report) separate from
formatting (how it looks), so the markdown template can be swapped for
HTML/PDF later without touching the data-gathering code.
"""

from __future__ import annotations
import datetime as dt

from config.constants import STATUS_EMOJI
from utils.helpers import format_date, format_pct
from reports.narrative import explain
from core.rag_engine import evaluate
from core.phase_analysis import phase_health


def build_report_data(project_data) -> dict:
    rag = evaluate(project_data)
    explanation = explain(project_data.project_name, rag)
    phases = phase_health(project_data)
    return {
        "project_name": project_data.project_name,
        "project_manager": project_data.project_manager or "Not specified in source file",
        "report_date": project_data.today or dt.datetime.utcnow(),
        "project_stage": project_data.project_stage or "Not specified",
        "rag": rag,
        "explanation": explanation,
        "phases": phases,
        "missing_fields": project_data.missing_fields,
        "pct_complete": project_data.pct_complete,
        "start_date": project_data.start_date,
        "end_date": project_data.end_date,
        "status_counts": project_data.status_counts,
    }


def render_markdown(data: dict) -> str:
    rag = data["rag"]
    lines = []
    lines.append("# Weekly Project Health Report")
    lines.append(f"**Project:** {data['project_name']}  ")
    lines.append(f"**Project Manager:** {data['project_manager']}  ")
    lines.append(f"**Report Date:** {format_date(data['report_date'])}  ")
    lines.append(f"**Current Stage:** {data['project_stage']}  ")
    lines.append("")
    lines.append(f"## Status: {STATUS_EMOJI.get(rag.status,'')} {rag.status}  (risk score: {rag.score}/100)")
    lines.append("")
    lines.append("### Why this status")
    lines.append(data["explanation"])
    lines.append("")

    lines.append("### Signal scorecard")
    lines.append("| Signal | Weight | Risk Score | Data Available |")
    lines.append("|---|---|---|---|")
    for s in rag.signals:
        lines.append(f"| {s.name} | {s.weight:.0%} | {s.score:.0f}/100 | {'Yes' if s.available else 'No — assumption used'} |")
    lines.append("")

    if data["missing_fields"]:
        lines.append("### Data quality notes")
        for m in data["missing_fields"]:
            lines.append(f"- {m}")
        lines.append("")

    lines.append("### Progress snapshot")
    lines.append(f"- Overall completion: {format_pct(data['pct_complete'])}")
    if data["start_date"] and data["end_date"]:
        lines.append(f"- Timeline: {format_date(data['start_date'])} → {format_date(data['end_date'])}")
    if data["status_counts"]:
        counts = ", ".join(f"{k}: {v}" for k, v in data["status_counts"].items())
        lines.append(f"- Task status mix: {counts}")
    lines.append("")

    if data["phases"]:
        lines.append("### Health by project phase")
        lines.append("| Phase | Tasks | Completed | Overdue | Avg % Complete |")
        lines.append("|---|---|---|---|---|")
        for phase, stats in sorted(data["phases"].items(), key=lambda kv: -kv[1]["overdue"]):
            lines.append(
                f"| {phase} | {stats['total']} | {stats['completed']} | {stats['overdue']} | "
                f"{stats['avg_pct_complete'] if stats['avg_pct_complete'] is not None else 'n/a'} |"
            )
        lines.append("")

    if rag.overdue_critical:
        lines.append("### Overdue critical-path tasks")
        for t in rag.overdue_critical[:10]:
            lines.append(f"- {t.name} (owner: {t.owner or 'unassigned'}, was due {format_date(t.end_date)})")
        lines.append("")

    return "\n".join(lines)


def generate_weekly_report(project_data) -> str:
    """Convenience wrapper: gather data + render in one call."""
    return render_markdown(build_report_data(project_data))
