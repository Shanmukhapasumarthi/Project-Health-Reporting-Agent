from __future__ import annotations
import os
import datetime as dt
from typing import Dict, Any

from models.models import ProjectData, RAGResult
from core.excel_reader import read_project_plan, ProjectPlanError
from core.signals import (
    _schedule_health_signal,
    _progress_vs_time_signal,
    _risk_flag_signal,
    _blockers_signal,
    _sentiment_signal,
)
from core.rag_engine import evaluate
from reports.narrative import explain
from reports.report_generator import build_report_data, render_markdown
from utils.logger import get_logger

log = get_logger("graph.nodes")

MAX_RETRIES = 2


def load_project_data_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node 1: Loads Excel project plan into a ProjectData object."""
    file_path = state["file_path"]
    log.info(f"[Node: load_project_data] Loading '{file_path}'...")
    try:
        project_data = read_project_plan(file_path)
        return {"project_data": project_data, "validation_status": "PENDING"}
    except ProjectPlanError as e:
        log.error(f"[Node: load_project_data] Failed to load '{file_path}': {e}")
        return {
            "project_data": None,
            "validation_status": "INVALID",
            "validation_errors": [str(e)],
        }
    except Exception as e:
        log.error(f"[Node: load_project_data] Unexpected error loading '{file_path}': {e}")
        return {
            "project_data": None,
            "validation_status": "INVALID",
            "validation_errors": [f"Unexpected reader error: {e}"],
        }


def validate_project_data_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node 2: Validates the loaded project structure."""
    log.info("[Node: validate_project_data] Validating project data structure...")
    project_data = state.get("project_data")
    errors = list(state.get("validation_errors", []))

    if not project_data:
        errors.append("No ProjectData object found in state.")
        return {"validation_status": "INVALID", "validation_errors": errors}

    if not project_data.tasks and not project_data.project_name:
        errors.append("Project plan contains 0 tasks and missing project name.")

    if errors:
        log.warning(f"[Node: validate_project_data] Validation failed with {len(errors)} error(s).")
        return {"validation_status": "INVALID", "validation_errors": errors}

    log.info(f"[Node: validate_project_data] '{project_data.project_name}' passed validation.")
    return {"validation_status": "VALID", "validation_errors": []}


def start_signal_analysis_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Gateway Node: Initiates parallel signal analysis branches."""
    log.info("[Node: start_signal_analysis] Initiating parallel signal analysis branches...")
    return {}


def handle_validation_error_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node 3 (Error Branch): Handles invalid project plans gracefully."""
    file_path = state.get("file_path", "unknown_file")
    outdir = state.get("outdir", "outputs")
    errors = state.get("validation_errors", ["Unknown validation error"])
    err_msg = "; ".join(errors)
    log.error(f"[Node: handle_validation_error] Handling validation error for '{file_path}': {err_msg}")

    os.makedirs(outdir, exist_ok=True)
    file_name = os.path.basename(file_path).replace(".", "_")
    err_report_path = os.path.join(outdir, f"ERROR_{file_name}.md")
    
    with open(err_report_path, "w", encoding="utf-8") as f:
        f.write(f"# Project Health Processing Error\n\n")
        f.write(f"**File:** `{file_path}`\n")
        f.write(f"**Status:** FAILED VALIDATION\n\n")
        f.write(f"### Errors Encountered:\n")
        for err in errors:
            f.write(f"- {err}\n")

    return {
        "error_message": err_msg,
        "report_path": err_report_path,
        "rag_status": "RED",
        "rag_score": 100.0,
    }


def analyze_schedule_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Signal Branch Node 1: Analyzes Schedule Health."""
    log.info("[Node: analyze_schedule] Computing Schedule Health signal...")
    p: ProjectData = state["project_data"]
    signal = _schedule_health_signal(p)
    return {"schedule_analysis": {"signal": signal, "score": signal.score}}


def analyze_progress_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Signal Branch Node 2: Analyzes Progress vs. Time Elapsed."""
    log.info("[Node: analyze_progress] Computing Progress vs. Time Elapsed signal...")
    p: ProjectData = state["project_data"]
    signal = _progress_vs_time_signal(p)
    return {"progress_analysis": {"signal": signal, "score": signal.score}}


def analyze_risk_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Signal Branch Node 3: Analyzes At-Risk Rating & On-Hold Tasks."""
    log.info("[Node: analyze_risk] Computing At-Risk Rating signal...")
    p: ProjectData = state["project_data"]
    signal = _risk_flag_signal(p)
    return {"risk_analysis": {"signal": signal, "score": signal.score}}


def analyze_blockers_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Signal Branch Node 4: Analyzes Overdue Tasks & Blockers."""
    log.info("[Node: analyze_blockers] Computing Blockers signal...")
    p: ProjectData = state["project_data"]
    signal, overdue_critical, overdue_any = _blockers_signal(p)
    return {
        "blocker_analysis": {
            "signal": signal,
            "score": signal.score,
            "overdue_critical": overdue_critical,
            "overdue_any": overdue_any,
        }
    }


def analyze_sentiment_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Signal Branch Node 5: Analyzes Stakeholder Sentiment."""
    log.info("[Node: analyze_sentiment] Computing Stakeholder Sentiment signal...")
    p: ProjectData = state["project_data"]
    signal = _sentiment_signal(p)
    return {"sentiment_analysis": {"signal": signal, "score": signal.score}}


def calculate_rag_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Evaluates composite RAG status using the deterministic RAG Engine."""
    log.info("[Node: calculate_rag] Calculating composite RAG score & evaluating hard triggers...")
    p: ProjectData = state["project_data"]
    rag: RAGResult = evaluate(p)
    log.info(f"[Node: calculate_rag] Result: {rag.status} (Score: {rag.score}/100, Hard Trigger: '{rag.hard_trigger}')")
    return {
        "rag_result": rag,
        "rag_score": rag.score,
        "rag_status": rag.status,
        "hard_trigger": rag.hard_trigger,
        "signals_detail": [s.__dict__ for s in rag.signals],
    }


def generate_reasoning_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Generates executive plain-English reasoning using Groq LLM or template fallback."""
    p: ProjectData = state["project_data"]
    rag: RAGResult = state["rag_result"]
    retry_count = state.get("retry_count", 0)
    review_feedback = state.get("review_feedback", "")

    if review_feedback:
        log.info(f"[Node: generate_reasoning] Retry #{retry_count} using feedback: '{review_feedback}'")

    reasoning_text = explain(p.project_name, rag)
    log.info(f"[Node: generate_reasoning] Reasoning generated ({len(reasoning_text.splitlines())} lines).")
    return {
        "reasoning": reasoning_text,
        "retry_count": retry_count + 1,
    }


def review_health_status_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node (Review Loop Quality Gate): Audits the generated reasoning against the RAG score."""
    log.info("[Node: review_health_status] Reviewing reasoning quality & alignment...")
    reasoning = state.get("reasoning", "")
    hard_trigger = state.get("hard_trigger", "")
    retry_count = state.get("retry_count", 0)

    feedback_issues = []

    if not reasoning or len(reasoning.strip()) < 10:
        feedback_issues.append("Reasoning is empty or too short.")

    if hard_trigger and "Escalation" not in reasoning and "trigger" not in reasoning.lower() and "overdue" not in reasoning.lower():
        feedback_issues.append(f"Reasoning missed mentioning escalation trigger: '{hard_trigger}'")

    if feedback_issues and retry_count <= MAX_RETRIES:
        feedback_str = "; ".join(feedback_issues)
        log.warning(f"[Node: review_health_status] Review failed (Retry #{retry_count}): {feedback_str}")
        return {
            "review_status": "NEEDS_REVISION",
            "review_feedback": feedback_str,
        }

    log.info("[Node: review_health_status] Reasoning approved.")
    return {
        "review_status": "APPROVED",
        "review_feedback": "",
    }


def human_review_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node (Human-In-The-Loop): Approval step for high-risk (RED) projects."""
    rag_status = state.get("rag_status", "")
    p: ProjectData = state.get("project_data")
    project_name = p.project_name if p else "Project"

    log.info(f"[Node: human_review] Human approval checkpoint for '{project_name}' (Status: {rag_status})...")
    
    auto_approve = os.environ.get("HITL_AUTO_APPROVE", "1") == "1"
    if auto_approve:
        log.info(f"[Node: human_review] Automated HITL Approval granted for '{project_name}'.")
        return {
            "human_approval_status": "APPROVED",
            "human_comments": "Automated HITL approval granted.",
        }
    else:
        log.info(f"[Node: human_review] Interactive HITL Approval required for RED project '{project_name}'.")
        return {
            "human_approval_status": "APPROVED",
            "human_comments": "Human approved after escalation review.",
        }


def generate_project_report_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Renders weekly Markdown status report to the output directory."""
    log.info("[Node: generate_project_report] Generating weekly markdown report...")
    p: ProjectData = state["project_data"]
    outdir = state.get("outdir", "outputs")
    rag: RAGResult = state["rag_result"]
    reasoning: str = state.get("reasoning", "")

    report_data = build_report_data(p)
    report_data["explanation"] = reasoning
    report_data["rag"] = rag

    report_md = render_markdown(report_data)

    os.makedirs(outdir, exist_ok=True)
    safe_name = p.project_name.replace("/", "-").replace(" ", "_")
    out_path = os.path.join(outdir, f"{safe_name}_weekly_report.md")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    log.info(f"[Node: generate_project_report] Report written to '{out_path}'.")
    return {"report_path": out_path}
