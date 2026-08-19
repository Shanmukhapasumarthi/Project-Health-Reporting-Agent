from __future__ import annotations
from typing import Dict, Any
from utils.logger import get_logger

log = get_logger("graph.edges")

MAX_RETRIES = 2


def route_after_validation(state: Dict[str, Any]) -> str:
    """Routes state based on validation outcome.
    'valid'   -> proceed to gateway node start_signal_analysis.
    'invalid' -> route to handle_validation_error node.
    """
    status = state.get("validation_status", "INVALID")
    if status == "VALID":
        log.info("[Edge: route_after_validation] Routing to start_signal_analysis gateway.")
        return "valid"
    log.warning("[Edge: route_after_validation] Routing to validation error handler.")
    return "invalid"


def route_after_review(state: Dict[str, Any]) -> str:
    """Routes state based on reasoning quality review and RAG status.
    'retry'  -> loop back to generate_reasoning for revision.
    'red'    -> reasoning approved & RAG status is RED (routes to human_review node).
    'normal' -> reasoning approved & RAG status is GREEN/AMBER (routes to generate_project_report).
    """
    status = state.get("review_status", "APPROVED")
    retry_count = state.get("retry_count", 0)
    rag_status = state.get("rag_status", "GREEN")

    if status == "NEEDS_REVISION" and retry_count <= MAX_RETRIES:
        log.info(f"[Edge: route_after_review] Quality check failed. Retrying reasoning (Attempt {retry_count}/{MAX_RETRIES}).")
        return "retry"
    
    log.info("[Edge: route_after_review] Quality check passed or max retries reached.")
    if rag_status == "RED":
        log.info("[Edge: route_after_review] Status is RED. Routing to Human-In-The-Loop review node.")
        return "red"
    
    log.info(f"[Edge: route_after_review] Status is {rag_status}. Routing to report generator.")
    return "normal"


def route_by_rag_status(state: Dict[str, Any]) -> str:
    """Explicit RAG status router.
    'red'    -> route to human_review node.
    'normal' -> route to generate_project_report node.
    """
    rag_status = state.get("rag_status", "GREEN")
    if rag_status == "RED":
        return "red"
    return "normal"


def route_after_human_review(state: Dict[str, Any]) -> str:
    """Routes state based on human review outcome.
    'approved' -> proceed to generate_project_report.
    'rejected' -> loop back to generate_reasoning for mandatory revision.
    """
    status = state.get("human_approval_status", "APPROVED")
    if status == "REJECTED":
        log.warning("[Edge: route_after_human_review] Human rejected report. Routing back to generate_reasoning.")
        return "rejected"
    log.info("[Edge: route_after_human_review] Human approved. Routing to report generator.")
    return "approved"
