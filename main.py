from __future__ import annotations
import argparse
import glob
import os
import sys

from graph.workflow import run_portfolio_workflow
from config import config as cfg
from utils.logger import get_logger

log = get_logger("main")


def run_once(paths: list[str], outdir: str):
    """Executes the portfolio health analysis via LangGraph orchestration."""
    log.info(f"Initiating LangGraph processing pipeline for {len(paths)} project(s)...")
    results, summary_path, pptx_path = run_portfolio_workflow(paths, outdir)
    return results, summary_path, pptx_path


def run_scheduled(paths: list[str], outdir: str, when: str):
    """Weekly automated scheduler mode."""
    import schedule
    import time

    day, hhmm = when[:6].lower(), when[6:]
    getattr(schedule.every(), day).at(hhmm).do(run_once, paths=paths, outdir=outdir)
    log.info(f"Scheduled LangGraph engine to run every {when}. Press Ctrl+C to stop.")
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
    ap = argparse.ArgumentParser(description="LangGraph Project Health Reporting Agent")
    ap.add_argument("--files", nargs="*", help="One or more .xlsx project plan files")
    ap.add_argument("--folder", help="Folder containing .xlsx project plan files")
    ap.add_argument("--outdir", default=cfg.DEFAULT_OUTDIR, help="Where to write reports")
    ap.add_argument("--schedule", help="e.g. monday08:00 to run weekly")
    args = ap.parse_args()

    paths = _validate_inputs(args.files, args.folder)

    if args.schedule:
        run_scheduled(paths, args.outdir, args.schedule)
    else:
        run_once(paths, args.outdir)


if __name__ == "__main__":
    main()
