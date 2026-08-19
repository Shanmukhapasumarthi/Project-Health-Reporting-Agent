from __future__ import annotations
import os
import json
from typing import List, Tuple, Dict, Any

from langgraph.graph import StateGraph, START, END

from graph.state import ProjectHealthState, create_initial_state
from graph.nodes import (
    load_project_data_node,
    validate_project_data_node,
    start_signal_analysis_node,
    handle_validation_error_node,
    analyze_schedule_node,
    analyze_progress_node,
    analyze_risk_node,
    analyze_blockers_node,
    analyze_sentiment_node,
    calculate_rag_node,
    generate_reasoning_node,
    review_health_status_node,
    human_review_node,
    generate_project_report_node,
)
from graph.edges import (
    route_after_validation,
    route_after_review,
    route_after_human_review,
)
from reports.portfolio_analyzer import ProjectResult, analyze_portfolio
from reports.presentation_generator import generate_presentation
from core.signals import compute_progress_gap
from core.phase_analysis import phase_health
from config import config as cfg
from utils.logger import get_logger

log = get_logger("graph.workflow")


def build_project_health_graph():
    """Assembles and compiles the Project Health Reporting Agent StateGraph."""
    builder = StateGraph(ProjectHealthState)

    # 1. Add Nodes
    builder.add_node("load_project_data", load_project_data_node)
    builder.add_node("validate_project_data", validate_project_data_node)
    builder.add_node("start_signal_analysis", start_signal_analysis_node)
    builder.add_node("handle_validation_error", handle_validation_error_node)

    # Parallel Signal Analysis Nodes
    builder.add_node("analyze_schedule", analyze_schedule_node)
    builder.add_node("analyze_progress", analyze_progress_node)
    builder.add_node("analyze_risk", analyze_risk_node)
    builder.add_node("analyze_blockers", analyze_blockers_node)
    builder.add_node("analyze_sentiment", analyze_sentiment_node)

    # Evaluation, Narrative, Quality Gate & Reporting Nodes
    builder.add_node("calculate_rag", calculate_rag_node)
    builder.add_node("generate_reasoning", generate_reasoning_node)
    builder.add_node("review_health_status", review_health_status_node)
    builder.add_node("human_review", human_review_node)
    builder.add_node("generate_project_report", generate_project_report_node)

    # 2. Connect Entry Point & Validation Flow
    builder.add_edge(START, "load_project_data")
    builder.add_edge("load_project_data", "validate_project_data")

    # Conditional Router: Validation outcome
    builder.add_conditional_edges(
        "validate_project_data",
        route_after_validation,
        {
            "valid": "start_signal_analysis",
            "invalid": "handle_validation_error",
        },
    )

    # Fan-Out: Parallel Signal Analysis Branches
    builder.add_edge("start_signal_analysis", "analyze_schedule")
    builder.add_edge("start_signal_analysis", "analyze_progress")
    builder.add_edge("start_signal_analysis", "analyze_risk")
    builder.add_edge("start_signal_analysis", "analyze_blockers")
    builder.add_edge("start_signal_analysis", "analyze_sentiment")

    # Fan-In: Join Parallel Signals into RAG Calculation Node
    builder.add_edge("analyze_schedule", "calculate_rag")
    builder.add_edge("analyze_progress", "calculate_rag")
    builder.add_edge("analyze_risk", "calculate_rag")
    builder.add_edge("analyze_blockers", "calculate_rag")
    builder.add_edge("analyze_sentiment", "calculate_rag")

    # Core Evaluation -> Narrative -> Quality Gate Loop
    builder.add_edge("calculate_rag", "generate_reasoning")
    builder.add_edge("generate_reasoning", "review_health_status")

    # Conditional Router: Quality Review & RAG Status Escalation
    builder.add_conditional_edges(
        "review_health_status",
        route_after_review,
        {
            "retry": "generate_reasoning",
            "red": "human_review",
            "normal": "generate_project_report",
        },
    )

    # Conditional Router: Human In The Loop Approval
    builder.add_conditional_edges(
        "human_review",
        route_after_human_review,
        {
            "approved": "generate_project_report",
            "rejected": "generate_reasoning",
        },
    )

    # Final Terminations
    builder.add_edge("generate_project_report", END)
    builder.add_edge("handle_validation_error", END)

    # Compile Graph Engine
    app = builder.compile()
    log.info("Project Health LangGraph compiled successfully.")
    return app


def get_graph_mermaid_ascii() -> str:
    """Returns a clean Mermaid diagram string of the LangGraph structure."""
    return """```mermaid
graph TD
    START([START]) --> load_project_data
    load_project_data --> validate_project_data
    
    validate_project_data -->|Valid| start_signal_analysis
    validate_project_data -->|Invalid| handle_validation_error
    
    start_signal_analysis --> analyze_schedule
    start_signal_analysis --> analyze_progress
    start_signal_analysis --> analyze_risk
    start_signal_analysis --> analyze_blockers
    start_signal_analysis --> analyze_sentiment
    
    analyze_schedule --> calculate_rag
    analyze_progress --> calculate_rag
    analyze_risk --> calculate_rag
    analyze_blockers --> calculate_rag
    analyze_sentiment --> calculate_rag
    
    calculate_rag --> generate_reasoning
    generate_reasoning --> review_health_status
    
    review_health_status -->|Needs Revision| generate_reasoning
    review_health_status -->|GREEN/AMBER| generate_project_report
    review_health_status -->|RED| human_review
    
    human_review -->|Approved| generate_project_report
    human_review -->|Rejected| generate_reasoning
    
    generate_project_report --> END([END])
    handle_validation_error --> END([END])
```"""


def run_project_graph(file_path: str, outdir: str = "outputs") -> ProjectHealthState:
    """Executes the compiled LangGraph workflow for a single project plan file."""
    graph = build_project_health_graph()
    initial_state = create_initial_state(file_path, outdir)
    final_state = graph.invoke(initial_state)
    return final_state


def state_to_project_result(state: ProjectHealthState) -> ProjectResult | None:
    """Converts a completed graph state into a ProjectResult dataclass for portfolio analysis."""
    p = state.get("project_data")
    rag = state.get("rag_result")

    if not p or not rag:
        return None

    return ProjectResult(
        project_name=p.project_name,
        project_manager=p.project_manager or "Not specified",
        status=rag.status,
        score=rag.score,
        pct_complete=p.pct_complete,
        project_stage=p.project_stage or "Not specified",
        at_risk_tag=p.at_risk,
        overdue_critical_count=len(rag.overdue_critical),
        overdue_any_count=len(rag.overdue_any),
        total_tasks=len(p.tasks),
        progress_gap=compute_progress_gap(p),
        phase_health=phase_health(p),
        hard_trigger=rag.hard_trigger,
    )


def run_portfolio_workflow(file_paths: List[str], outdir: str = "outputs") -> Tuple[List[ProjectResult], str, str]:
    """Orchestrates portfolio-wide analysis across multiple projects using LangGraph."""
    log.info(f"Starting LangGraph portfolio processing across {len(file_paths)} project(s)...")

    results: List[ProjectResult] = []
    report_paths: List[str] = []

    for path in file_paths:
        final_state = run_project_graph(path, outdir)
        res = state_to_project_result(final_state)
        if res:
            results.append(res)
            report_paths.append(final_state.get("report_path", ""))
        else:
            log.error(f"Skipping portfolio inclusion for '{path}' due to execution failure.")

    if not results:
        log.error("No projects completed successfully. Portfolio generation aborted.")
        return [], "", ""

    os.makedirs(outdir, exist_ok=True)

    # 1. Portfolio Trend Analysis
    analysis = analyze_portfolio(results)
    summary_path = os.path.join(outdir, cfg.PORTFOLIO_SUMMARY_FILENAME)
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "portfolio": {
                    "project_count": analysis.project_count,
                    "status_counts": analysis.status_counts,
                    "avg_score": analysis.avg_score,
                    "avg_pct_complete": analysis.avg_pct_complete,
                    "sample_size_caveat": analysis.sample_size_caveat,
                    "at_risk_mismatches": analysis.at_risk_mismatches,
                    "overdue_prevalence": analysis.overdue_prevalence,
                    "phase_hotspots": analysis.phase_hotspots,
                    "progress_gap_ranking": analysis.progress_gap_ranking,
                    "insights": analysis.insights,
                    "recommendations": analysis.recommendations,
                },
                "projects": [r.__dict__ for r in results],
            },
            f,
            indent=2,
            default=str,
        )
    log.info(f"Portfolio summary written to {summary_path}")

    # 2. Executive Presentation Generation
    pptx_path = os.path.join(outdir, cfg.PRESENTATION_FILENAME)
    generate_presentation(analysis, results, pptx_path)
    log.info(f"Executive presentation written to {pptx_path}")

    return results, summary_path, pptx_path
