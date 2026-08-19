from __future__ import annotations
from typing import TypedDict, Optional, List, Dict, Any
from models.models import ProjectData, RAGResult


class ProjectHealthState(TypedDict, total=False):
    # Core Inputs
    file_path: str
    outdir: str
    
    # Data Layer
    project_data: Optional[ProjectData]
    validation_status: str  # "VALID" | "INVALID"
    validation_errors: List[str]
    
    # Signal Analysis Nodes (Parallel Execution outputs)
    schedule_analysis: Optional[Dict[str, Any]]
    progress_analysis: Optional[Dict[str, Any]]
    risk_analysis: Optional[Dict[str, Any]]
    blocker_analysis: Optional[Dict[str, Any]]
    sentiment_analysis: Optional[Dict[str, Any]]
    
    # RAG Engine Evaluation
    rag_result: Optional[RAGResult]
    rag_score: float
    rag_status: str  # "GREEN" | "AMBER" | "RED"
    hard_trigger: str
    
    # LLM Reasoning & Quality Control (Review Loop)
    reasoning: str
    review_status: str  # "APPROVED" | "NEEDS_REVISION"
    review_feedback: str
    retry_count: int
    
    # Human-In-The-Loop (HITL) Approval
    human_approval_status: str  # "PENDING" | "APPROVED" | "REJECTED" | "SKIPPED"
    human_comments: str
    
    # Outputs & Tracking
    report_path: Optional[str]
    error_message: Optional[str]


def create_initial_state(file_path: str, outdir: str = "outputs") -> ProjectHealthState:
    """Helper factory to create a clean initial state for a project graph execution."""
    return {
        "file_path": file_path,
        "outdir": outdir,
        "validation_status": "PENDING",
        "validation_errors": [],
        "retry_count": 0,
        "review_status": "PENDING",
        "review_feedback": "",
        "human_approval_status": "PENDING",
        "human_comments": "",
    }
