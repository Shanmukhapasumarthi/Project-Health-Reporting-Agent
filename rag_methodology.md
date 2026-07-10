# RAG Methodology — Project Health Reporting Agent

## Goal
Convert raw project plan data (Smartsheet/MS Project–style exports) into a defensible Green / Amber / Red status, plus a plain-English explanation, without a human re-reading the sheet every week.

# RAG Status Definition

| Status | Meaning | Recommended Action |
|--------|---------|--------------------|
| 🟢 **Green** | The project is progressing according to plan with no significant risks. | Continue regular monitoring. |
| 🟡 **Amber** | The project has emerging risks that require attention but remain manageable. | Review risks and implement mitigation actions. |
| 🔴 **Red** | The project has critical issues that threaten successful delivery. | Immediate escalation and recovery planning are required. |

## The five signals

| # | Signal | Weight* | What it measures | Source columns |
|---|--------|---------|-------------------|------------------|
| 1 | **Schedule Health** | 40% | The project's own baseline-vs-actual rollup, already computed by the planning tool (Red/Yellow/Green) | `Schedule Health` (Summary + project row) |
| 2 | **Progress vs. Time Elapsed** | 20% | Is % complete keeping pace with % of timeline used? `expected% = elapsed_days/total_days`; gap = expected − actual | `Start Date`, `End Date`, `% Complete`, today's date |
| 3 | **At-Risk Rating / On-Hold Tasks** | 15% | Leadership's own risk tag, boosted by any tasks currently on hold | `At Risk?` (High/Med/Low), `On Hold?` |
| 4 | **Blockers** | 15% | Overdue critical-path tasks, overdue tasks generally, and comments flagging pending/blocked items | `Critical ?`, `End Date` vs today, `Status Comment`, `Comments` sheet |
| 5 | **Stakeholder Sentiment** | 10% | Keyword scan of status/stakeholder comments for negative language (delay, pending, escalation, blocked) vs. positive (approved, signed off, on track) | `Status Comment`, `Comments` sheet |

\* **Budget burn is explicitly out of scope for this data source** — none of the sample project plans contain cost/budget columns. Rather than fabricate a number, the agent flags *"Budget data unavailable"* in every report and **redistributes that signal's intended weight proportionally across the other five**, so the score always sums correctly. If a future project plan does include budget actuals-vs-plan, it should be added back in at ~15% weight (burn rate vs. % complete).

## Scoring
Each signal is scored 0 (healthy) → 100 (severe). The composite score is the weighted sum:

# RAG Thresholds

| Composite Score | Overall Status |
|-----------------|----------------|
| **0 – 30** | 🟢 Green |
| **31 – 60** | 🟡 Amber |
| **61 – 100** | 🔴 Red |


## Hard-trigger overrides
A weighted average can hide a single severe red flag. Two conditions force RED regardless of the composite score:
- The source data's own `Schedule Health` is already **Red**.
- **2 or more critical-path tasks** are overdue and not complete.

This mirrors how a real PM would think: you don't average away a burning critical-path issue just because everything else looks fine.

## Assumptions made about the data
1. **No budget/cost columns exist** in the sample files → budget signal is skipped, not guessed (see above).
2. **"Today"** is read from the `Today's Date` field in the Summary tab when present; otherwise the system clock is used.
3. **Missing fields never crash the agent** — a blank `% Complete`, unparseable date (`#UNPARSEABLE`), or missing `Project Name` is recorded as an explicit "data unavailable" note and the affected signal falls back to a neutral score (50/100) rather than being silently treated as healthy.
4. **`Phase/Milestone`** values are only populated on some rows (varies by client/PM); where present they're used for phase-level trend analysis (e.g. "delays cluster in UAT"); where absent, tasks are grouped as "Unclassified" and phase trend analysis is simply thinner for that project.
5. **Sentiment analysis is keyword-based**, not a full LLM call, in the base agent — this keeps it deterministic and fast for every run. An optional LLM pass (Groq) can be layered on for richer, more nuanced narrative generation (see README).

# Handling Missing or Incomplete Data

Project plans frequently contain incomplete or inconsistent information. The agent is designed to continue operating without failing.

The following assumptions are applied:

- Missing Project Name → Use the file name.
- Missing Today's Date → Use the system date.
- Missing Percentage Complete → Use a neutral score.
- Invalid or unparseable dates → Record as a data quality issue.
- Missing comments → Skip sentiment analysis.
- Missing Phase information → Group tasks under **Unclassified**.

Every missing field is explicitly documented in the generated report.

# Decision Strategy

The project health decision is based on **deterministic business rules** rather than an LLM.

This approach provides:

- Explainable decisions
- Consistent outputs
- Repeatable results
- Transparent scoring
- Easier validation by project stakeholders

An optional Large Language Model (Groq) may be used only to improve the readability of the explanation. The LLM never determines the RAG status itself.

# Scalability

The methodology is independent of the number of projects being analyzed.

The same decision framework can be applied consistently to:

- Individual projects
- Weekly portfolio reporting
- Monthly executive summaries
- Large collections of project plans