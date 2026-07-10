"""
config.py
---------
Every tunable number in the RAG methodology lives here, and nowhere else.
If a PMO lead wants to re-weight signals or change the Amber/Red cutoff,
this is the only file that should need editing.

See rag_methodology.md for the reasoning behind each of these values.
"""

from config.constants import GREEN, AMBER, RED

# ---------------------------------------------------------------------------
# Signal weights (must sum to 1.0). Budget burn is intentionally absent —
# it is not present in the source data; rag_engine redistributes weight
# across these five proportionally rather than guessing a budget score.
# ---------------------------------------------------------------------------
SIGNAL_WEIGHTS = {
    "schedule_health": 0.40,
    "progress_vs_time": 0.20,
    "at_risk_rating": 0.15,
    "blockers": 0.15,
    "sentiment": 0.10,
}

# ---------------------------------------------------------------------------
# RAG thresholds (composite score is 0-100, higher = worse)
# ---------------------------------------------------------------------------
RAG_THRESHOLDS = {
    GREEN: (0, 30),
    AMBER: (31, 60),
    RED: (61, 100),
}

# ---------------------------------------------------------------------------
# Hard-trigger overrides — force RED regardless of the weighted composite
# ---------------------------------------------------------------------------
MIN_OVERDUE_CRITICAL_FOR_HARD_RED = 2

# ---------------------------------------------------------------------------
# Signal 1: Schedule Health rollup -> risk score mapping
# ---------------------------------------------------------------------------
SCHEDULE_HEALTH_SCORE_MAP = {"green": 0, "yellow": 55, "red": 100}
SCHEDULE_HEALTH_DEFAULT_SCORE = 50  # used when the field is missing

# ---------------------------------------------------------------------------
# Signal 2: Progress vs. time elapsed
# ---------------------------------------------------------------------------
PROGRESS_GAP_TO_RISK_MULTIPLIER = 2.5  # each point behind plan = this much risk
PROGRESS_DEFAULT_SCORE = 50

# ---------------------------------------------------------------------------
# Signal 3: At-risk rating / on-hold tasks
# ---------------------------------------------------------------------------
AT_RISK_SCORE_MAP = {"high": 90, "medium": 55, "low": 20}
AT_RISK_DEFAULT_SCORE = 30
ON_HOLD_RISK_PER_TASK = 5
ON_HOLD_RISK_CAP = 100

# ---------------------------------------------------------------------------
# Signal 4: Blockers (overdue critical tasks, overdue tasks, flagged comments)
# ---------------------------------------------------------------------------
RISK_PER_OVERDUE_CRITICAL_TASK = 15
MAX_RISK_FROM_OVERDUE_CRITICAL = 60
RISK_PER_OVERDUE_OTHER_TASK = 2
MAX_RISK_FROM_OVERDUE_OTHER = 20
RISK_PER_NEGATIVE_COMMENT = 4
MAX_RISK_FROM_COMMENTS = 20

# ---------------------------------------------------------------------------
# Signal 5: Stakeholder sentiment
# ---------------------------------------------------------------------------
SENTIMENT_DEFAULT_SCORE = 30
SENTIMENT_RATIO_MULTIPLIER = 130
SENTIMENT_POSITIVE_DISCOUNT_PER_HIT = 5

NEGATIVE_KEYWORDS = [
    "delay", "delayed", "pending", "escalation", "escalate", "blocked",
    "block", "issue", "concern", "yet to", "awaiting", "risk", "overdue",
    "not received", "not receive", "recieve", "impact", "impacted",
    "unhappy", "dissatisfi", "hold", "slip",
]
POSITIVE_KEYWORDS = [
    "completed", "approved", "signed off", "sign off", "on track",
    "resolved", "closed", "no issues", "confirmed",
]

# ---------------------------------------------------------------------------
# Portfolio analysis (Phase 3 trend detection)
# ---------------------------------------------------------------------------
# A leadership "At Risk" tag is considered "mismatched" with the computed
# score if the gap exceeds this many points (0-100 scale).
AT_RISK_TAG_SCORE_MISMATCH_THRESHOLD = 25
AT_RISK_TAG_NUMERIC = {"high": 90, "medium": 55, "low": 20}

# A phase is called out as an emerging risk if its overdue-task rate
# (overdue / total tasks in that phase, portfolio-wide) exceeds this.
PHASE_OVERDUE_RATE_FLAG_THRESHOLD = 0.15

# ---------------------------------------------------------------------------
# LLM narrative generation (optional; template fallback always available)
# ---------------------------------------------------------------------------
GROQ_MODEL = "llama-3.1-8b-instant"
GROQ_API_KEY_ENV_VAR = "GROQ_API_KEY"
GROQ_TEMPERATURE = 0.3
GROQ_MAX_TOKENS = 400

# ---------------------------------------------------------------------------
# I/O defaults
# ---------------------------------------------------------------------------
DEFAULT_OUTDIR = "outputs"
PORTFOLIO_SUMMARY_FILENAME = "portfolio_summary.json"
PRESENTATION_FILENAME = "Executive_Portfolio_Health_Presentation.pptx"
