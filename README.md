# Project Health Reporting Agent

An AI-powered Project Health Reporting Agent that automatically analyzes project plans, determines project health using a deterministic Red-Amber-Green (RAG) methodology, generates weekly project reports, and produces a monthly executive portfolio presentation.

---

# Project Overview

Leadership teams often spend significant time collecting weekly project updates from Project Managers. This project automates that process by reading project plans, evaluating project health using predefined business rules, generating plain-English explanations, and producing executive-ready reports.

The solution is designed to work with Smartsheet/MS Project-style Excel exports and scales from a few projects to an entire portfolio.

---

# Features

- Reads Excel project plans automatically
- Calculates project health using a deterministic RAG framework
- Generates plain-English reasoning behind every RAG decision
- Handles incomplete or messy project data gracefully
- Produces weekly Markdown reports for every project
- Performs cross-project portfolio analysis
- Identifies portfolio-wide trends and risks
- Generates a fully automated executive PowerPoint presentation
- Optional AI-generated explanations using Groq LLM
- Can be scheduled to run weekly

---

# Project Structure

```
project_health_agent_deliverable/

│── main.py

├── config/
│   ├── config.py
│   └── constants.py

├── core/
│   ├── excel_reader.py
│   ├── signals.py
│   ├── rag_engine.py
│   └── phase_analysis.py

├── reports/
│   ├── narrative.py
│   ├── report_generator.py
│   ├── portfolio_analyzer.py
│   └── presentation_generator.py

├── models/
│   └── models.py

├── utils/
│   ├── helpers.py
│   └── logger.py

├── project_plans/
│   ├── Project Plan B.xlsx
│   └── S2P Project.xlsx

├── outputs/

├── rag_methodology.md

└── README.md
```

---

# RAG Decision Methodology

The project determines project health using five weighted business signals.

| Signal | Weight |
|---------|---------|
| Schedule Health | 40% |
| Progress vs Time Elapsed | 20% |
| At-Risk Rating / On-Hold Tasks | 15% |
| Blockers | 15% |
| Stakeholder Sentiment | 10% |

Budget burn was intentionally excluded because the supplied project plans contain no budget or financial information. Rather than inventing values, the system reports the signal as unavailable and redistributes its weight across the remaining signals.

---

# RAG Decision Matrix

| Status | Meaning | Typical Action |
|----------|-------------------------------|-----------------------------|
| 🟢 Green | Project is progressing as planned with no significant risks. | Continue normal monitoring. |
| 🟡 Amber | Emerging risks require attention before they become critical. | Review and mitigate identified risks. |
| 🔴 Red | Project has significant schedule issues or critical blockers. | Immediate leadership escalation and recovery planning. |

---

# Hard Trigger Rules

Certain situations automatically force the project into **RED** regardless of the weighted score.

These include:

- Schedule Health is already marked as **Red**
- Two or more critical-path tasks are overdue

This prevents severe project issues from being hidden by averaging.

---

# Design Decisions

## Deterministic RAG Engine

The project health decision is produced using deterministic business rules rather than an LLM.

This guarantees:

- Explainable decisions
- Repeatable results
- Consistent outputs
- Executive trust

The optional LLM is used only for improving the natural-language explanation and never determines the RAG status.

---

## Handling Missing Data

The agent never crashes because of incomplete project plans.

Examples include:

- Missing Project Name
- Missing % Complete
- Invalid Dates
- #UNPARSEABLE values
- Missing Budget Information

Whenever information is unavailable, the report explicitly records the missing field and falls back to a neutral assumption instead of treating missing data as healthy.

---

# Workflow

```
Excel Project Plans
        │
        ▼
Excel Reader
        │
        ▼
Signal Extraction
        │
        ▼
RAG Engine
        │
        ▼
Weekly Report Generator
        │
        ├──────────────► Weekly Markdown Report
        │
        ▼
Portfolio Analyzer
        │
        ▼
Executive Presentation Generator
        │
        ▼
PowerPoint Presentation
```

---

# Output Files

After execution, the project generates:

```
outputs/

Project_Plan_B_weekly_report.md

S2P_Project_weekly_report.md

portfolio_summary.json

Executive_Portfolio_Health_Presentation.pptx
```

---

# Running the Project

Run against all project plans inside the project_plans folder.

```bash
python main.py --folder project_plans
```

Specify a custom output directory.

```bash
python main.py --folder project_plans --outdir outputs
```

Process specific project plans.

```bash
python main.py --files "project_plans/Project Plan B.xlsx" "project_plans/S2P Project.xlsx"
```

Bonus (weekly scheduling)

```bash
python main.py --folder project_plans --schedule monday08:00
```

---

# Optional LLM Integration

If a `GROQ_API_KEY` is available, the system generates richer executive explanations using the Groq API.

If no API key is provided, the application automatically falls back to a deterministic template.

The core project health decision never depends on the LLM.

---

# Libraries Used

- openpyxl
- python-pptx
- schedule
- groq (optional)

---

# Assumptions

- Budget information is unavailable in the supplied project plans.
- Today's Date is taken from the Summary sheet if available; otherwise, the system clock is used.
- Missing values never stop execution.
- Sentiment analysis is keyword-based.
- The methodology scales to portfolios containing many projects.

---

# Future Improvements

- Budget burn analysis
- Advanced NLP-based stakeholder sentiment
- Interactive dashboard
- FastAPI deployment
- Web frontend
- Email report automation
- Database integration
- Multi-project trend analytics

---

# Deliverables

- One-page RAG Methodology
- Working AI Agent
- Weekly Project Reports
- Portfolio Summary
- Executive PowerPoint Presentation
- README Documentation

---