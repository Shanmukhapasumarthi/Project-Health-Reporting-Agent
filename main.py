r"""
main.py
-------
Entry point for the Project Health Reporting Agent.

Usage (run from the parent directory of project_health_agent/):
    # Run once, over one or more project plan files, write reports to ./outputs
    python -m project_health_agent.main --files "Project_Plan_B.xlsx" "S2P_Project.xlsx" --outdir outputs

    # Run once over every .xlsx in a folder (works for 2 files or 200)
    python -m project_health_agent.main --folder ./project_plans --outdir outputs

    # Bonus: run automatically every Monday 8am (keeps running in foreground)
    python -m project_health_agent.main --folder ./project_plans --outdir outputs --schedule monday08:00

Pipeline:
    .xlsx --> excel_reader --> rag_engine --> report_generator --> weekly .md report (per project)
                                          \--> portfolio_analyzer --> presentation_generator --> .pptx

Optional: set GROQ_API_KEY in your environment to get LLM-generated
explanations (reports/narrative.py falls back to a deterministic template
if unset, so the agent always works even without an API key).
"""

from __future__ import annotations
import argparse
import glob
import json
import os

from core.excel_reader import read_project_plan, ProjectPlanError
from core.rag_engine import evaluate
from core.phase_analysis import phase_health
from reports.report_generator import generate_weekly_report
from reports.portfolio_analyzer import ProjectResult, analyze_portfolio
from reports.presentation_generator import generate_presentation
from config import config as cfg
from utils.logger import get_logger

log = get_logger("main")


def process_file(path: str, outdir: str) -> tuple:
    """Returns (ProjectResult, weekly_report_path) or raises ProjectPlanError."""
    project_data = read_project_plan(path)
    rag = evaluate(project_data)
    report_md = generate_weekly_report(project_data)

    os.makedirs(outdir, exist_ok=True)
    safe_name = project_data.project_name.replace("/", "-").replace(" ", "_")
    out_path = os.path.join(outdir, f"{safe_name}_weekly_report.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    from core.signals import compute_progress_gap
    result = ProjectResult(
        project_name=project_data.project_name,
        project_manager=project_data.project_manager or "Not specified",
        status=rag.status,
        score=rag.score,
        pct_complete=project_data.pct_complete,
        project_stage=project_data.project_stage or "Not specified",
        at_risk_tag=project_data.at_risk,
        overdue_critical_count=len(rag.overdue_critical),
        overdue_any_count=len(rag.overdue_any),
        total_tasks=len(project_data.tasks),
        progress_gap=compute_progress_gap(project_data),
        phase_health=phase_health(project_data),
        hard_trigger=rag.hard_trigger,
    )

    log.info(f"[{rag.status}] {project_data.project_name} (score {rag.score}/100) -> {out_path}")
    return result, out_path


def run_once(paths, outdir):
    results = []
    report_paths = []
    for p in paths:
        try:
            result, report_path = process_file(p, outdir)
            results.append(result)
            report_paths.append(report_path)
        except ProjectPlanError as e:
            log.error(f"Skipping '{p}': {e}")
        except Exception as e:
            log.error(f"Unexpected error processing '{p}': {e}")

    if not results:
        log.error("No project plans could be processed successfully. Aborting portfolio analysis.")
        return [], None, None

    os.makedirs(outdir, exist_ok=True)

    # Phase 3a: cross-project trend analysis
    analysis = analyze_portfolio(results)
    summary_path = os.path.join(outdir, cfg.PORTFOLIO_SUMMARY_FILENAME)
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump({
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
        }, f, indent=2, default=str)
    log.info(f"Portfolio summary written to {summary_path}")

    # Phase 3b: fully automated executive presentation
    pptx_path = os.path.join(outdir, cfg.PRESENTATION_FILENAME)
    generate_presentation(analysis, results, pptx_path)
    log.info(f"Executive presentation written to {pptx_path}")

    return results, summary_path, pptx_path


def run_scheduled(paths, outdir, when: str):
    """Bonus: weekly schedule, e.g. --schedule monday08:00"""
    import schedule
    import time

    day, hhmm = when[:6].lower(), when[6:]
    getattr(schedule.every(), day).at(hhmm).do(run_once, paths=paths, outdir=outdir)
    log.info(f"Scheduled to run every {when}. Press Ctrl+C to stop.")
    while True:
        schedule.run_pending()
        time.sleep(30)


def _validate_inputs(files, folder):
    paths = list(files or [])
    if folder:
        if not os.path.isdir(folder):
            raise SystemExit(f"Error: folder '{folder}' does not exist.")
        paths += glob.glob(os.path.join(folder, "*.xlsx"))
    if not paths:
        raise SystemExit("Error: no input files found. Provide --files or --folder with .xlsx project plans.")
    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        raise SystemExit(f"Error: file(s) not found: {', '.join(missing)}")
    return paths


def main():
    ap = argparse.ArgumentParser(description="Project Health Reporting Agent")
    ap.add_argument("--files", nargs="*", help="One or more .xlsx project plan files")
    ap.add_argument("--folder", help="Folder containing .xlsx project plan files")
    ap.add_argument("--outdir", default=cfg.DEFAULT_OUTDIR, help="Where to write reports")
    ap.add_argument("--schedule", help="e.g. monday08:00 to run weekly (bonus feature)")
    args = ap.parse_args()

    paths = _validate_inputs(args.files, args.folder)

    if args.schedule:
        run_scheduled(paths, args.outdir, args.schedule)
    else:
        run_once(paths, args.outdir)


if __name__ == "__main__":
    main()
