"""
excel_reader.py
----------------
Reads a Smartsheet-style "Project Plan" export (.xlsx) and turns it into a
clean, agent-friendly ProjectData object (see models.py).

Design principle: NEVER crash on messy data. Every field is read defensively;
missing/garbled values are recorded as "unavailable" rather than raising.
"""

from __future__ import annotations

import datetime as dt
import os
from typing import Optional

import openpyxl

from config.constants import UNPARSEABLE_MARKERS, SHEET_COMMENTS, SHEET_SUMMARY, SUPPORTED_EXTENSION
from models.models import Task, ProjectData
from utils.logger import get_logger

log = get_logger("excel_reader")


class ProjectPlanError(Exception):
    """Raised for problems reading a project plan file, with a friendly message."""


def clean(value):
    """Return None for any blank/garbled Excel cell, otherwise the raw value."""
    if value in UNPARSEABLE_MARKERS:
        return None
    if isinstance(value, str) and value.strip().upper() in UNPARSEABLE_MARKERS:
        return None
    return value


def clean_str(value) -> Optional[str]:
    v = clean(value)
    if v is None:
        return None
    return str(v).strip() or None


def clean_date(value) -> Optional[dt.datetime]:
    v = clean(value)
    if isinstance(v, dt.datetime):
        return v
    if isinstance(v, dt.date):
        return dt.datetime(v.year, v.month, v.day)
    return None


def clean_pct(value) -> Optional[float]:
    v = clean(value)
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v * 100 if v <= 1.0 else v


def _find_plan_sheet(wb) -> str:
    """The main plan sheet is the one that isn't 'Comments' or 'Summary'."""
    for name in wb.sheetnames:
        if name not in (SHEET_COMMENTS, SHEET_SUMMARY):
            return name
    return wb.sheetnames[0]


def read_summary_sheet(wb) -> dict:
    """Summary sheet is a two-column key/value layout. Read defensively."""
    out = {}
    if SHEET_SUMMARY not in wb.sheetnames:
        return out
    ws = wb[SHEET_SUMMARY]
    for r in range(1, ws.max_row + 1):
        key = clean_str(ws.cell(row=r, column=1).value)
        val = ws.cell(row=r, column=2).value
        if key:
            out[key] = val
    return out


def read_comments_sheet(wb) -> list:
    """Comments sheet: [Row ref, Comment text, Author, Date] triplets with
    blank separator rows. Handle any layout gracefully."""
    comments = []
    if SHEET_COMMENTS not in wb.sheetnames:
        return comments
    ws = wb[SHEET_COMMENTS]
    for r in range(1, ws.max_row + 1):
        row_ref = clean_str(ws.cell(row=r, column=1).value)
        text = clean_str(ws.cell(row=r, column=2).value)
        author = clean_str(ws.cell(row=r, column=3).value)
        date = clean_str(ws.cell(row=r, column=4).value)
        if text:
            comments.append({"row_ref": row_ref, "text": text, "author": author, "date": date})
    return comments


def _validate_path(path: str):
    if not os.path.exists(path):
        raise ProjectPlanError(f"File not found: {path}")
    if not path.lower().endswith(SUPPORTED_EXTENSION):
        raise ProjectPlanError(
            f"Unsupported file type for '{path}' — only {SUPPORTED_EXTENSION} is supported."
        )


def read_project_plan(path: str) -> ProjectData:
    _validate_path(path)
    try:
        wb = openpyxl.load_workbook(path, data_only=True)
    except Exception as e:
        raise ProjectPlanError(f"Could not open '{path}' — file may be corrupted. ({e})")

    plan_sheet_name = _find_plan_sheet(wb)
    ws = wb[plan_sheet_name]

    headers = [clean_str(ws.cell(row=1, column=c).value) for c in range(1, ws.max_column + 1)]
    col = {h: i + 1 for i, h in enumerate(headers) if h}

    def cell(r, name):
        c = col.get(name)
        return ws.cell(row=r, column=c).value if c else None

    summary = read_summary_sheet(wb)
    standalone_comments = read_comments_sheet(wb)

    missing_fields = []

    project_name = clean_str(summary.get("Project Name")) or clean_str(cell(2, "Project Name"))
    if not project_name:
        project_name = os.path.basename(path).rsplit(".", 1)[0].replace("_", " ")
        missing_fields.append("Project Name (used file name as fallback)")
        log.warning(f"'{path}': Project Name missing, using file name fallback.")

    project_manager = clean_str(summary.get("Project Manager")) or clean_str(cell(2, "Project Manager"))
    start_date = clean_date(summary.get("Project Start Date")) or clean_date(cell(2, "Start Date"))
    end_date = clean_date(summary.get("Project End Date")) or clean_date(cell(2, "End Date"))
    today = clean_date(summary.get("Today's Date")) or dt.datetime.utcnow()

    pct_complete = clean_pct(summary.get("% Complete"))
    if pct_complete is None:
        pct_complete = clean_pct(cell(2, "% Complete"))
        if pct_complete is None:
            missing_fields.append("% Complete")
            log.warning(f"'{path}': % Complete missing at both summary and project-row level.")

    schedule_health = clean_str(summary.get("Schedule Health")) or clean_str(cell(2, "Schedule Health"))
    if not schedule_health:
        missing_fields.append("Schedule Health")
        log.warning(f"'{path}': Schedule Health missing.")

    at_risk = clean_str(summary.get("At Risk"))
    project_stage = clean_str(summary.get("Project Stage"))
    project_status = clean_str(summary.get("Project Status"))

    duration_days = None
    dur_raw = summary.get("Duration")
    if dur_raw is not None:
        try:
            duration_days = float(dur_raw)
        except (TypeError, ValueError):
            pass

    status_counts = {}
    for key in ("Not Started", "In Progress", "Completed", "On Hold"):
        v = summary.get(key)
        if isinstance(v, (int, float)):
            status_counts[key] = int(v)

    if not any("budget" in (h or "").lower() for h in headers):
        missing_fields.append("Budget / cost data (not present in source file)")

    tasks = []
    for r in range(2, ws.max_row + 1):
        name = clean_str(cell(r, "Task Name"))
        if not name:
            continue  # skip fully blank rows
        tasks.append(Task(
            name=name,
            phase=clean_str(cell(r, "Phase/Milestone")),
            status=clean_str(cell(r, "Status")),
            pct_complete=clean_pct(cell(r, "% Complete")),
            start_date=clean_date(cell(r, "Start Date")),
            end_date=clean_date(cell(r, "End Date")),
            schedule_health=clean_str(cell(r, "Schedule Health")),
            is_critical=bool(clean(cell(r, "Critical ?"))),
            on_hold=bool(clean(cell(r, "On Hold?"))),
            status_comment=clean_str(cell(r, "Status Comment")),
            comments=clean_str(cell(r, "Comments")),
            owner=clean_str(cell(r, "Owner")) or clean_str(cell(r, "Assigned To")),
        ))

    log.info(f"'{path}': parsed {len(tasks)} tasks, {len(missing_fields)} data-quality notes.")

    return ProjectData(
        file_name=os.path.basename(path),
        project_name=project_name,
        project_manager=project_manager,
        start_date=start_date,
        end_date=end_date,
        today=today,
        pct_complete=pct_complete,
        schedule_health=schedule_health,
        at_risk=at_risk,
        project_stage=project_stage,
        project_status=project_status,
        duration_days=duration_days,
        status_counts=status_counts,
        tasks=tasks,
        standalone_comments=standalone_comments,
        missing_fields=missing_fields,
    )
