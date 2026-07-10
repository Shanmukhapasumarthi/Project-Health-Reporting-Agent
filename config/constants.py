"""
constants.py
------------
Fixed labels and enums that describe the domain — as opposed to config.py,
which holds *tunable* numbers (weights, thresholds, keyword lists). If a
value is something a PMO lead might reasonably want to adjust, it belongs
in config.py, not here.
"""

# RAG status labels
GREEN = "GREEN"
AMBER = "AMBER"
RED = "RED"

STATUS_EMOJI = {GREEN: "🟢", AMBER: "🟡", RED: "🔴"}

# RAG palette (hex, no '#') — shared by markdown reports and the pptx deck
STATUS_COLOR_HEX = {GREEN: "1E7A3E", AMBER: "B8720A", RED: "B3261E"}

# Task/project status values as they appear in the source Excel files
STATUS_COMPLETED = "completed"
STATUS_NOT_APPLICABLE = "not applicable"
STATUS_ON_HOLD = "on hold"

# Sheet name conventions used by the Smartsheet-style export
SHEET_COMMENTS = "Comments"
SHEET_SUMMARY = "Summary"

# Values openpyxl / the source tool uses to mark a broken formula/cell
UNPARSEABLE_MARKERS = {"#UNPARSEABLE", "#N/A", "#REF!", "#VALUE!", "", None}

# Supported input file extension
SUPPORTED_EXTENSION = ".xlsx"
