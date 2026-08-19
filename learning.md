# Project Health Reporting Agent — Comprehensive Learning Guide (`learning.md`)

This guide explains the entire **Project Health Reporting Agent**, its upgrade to **LangGraph orchestration**, its **Streamlit Web Dashboard UI**, and what happens in every single line of code across all modules.

---

## Table of Contents
1. [Project Purpose & Executive Problem](#1-project-purpose--executive-problem)
2. [LangGraph Core Concepts Explained](#2-langgraph-core-concepts-explained)
3. [Architecture & Workflow Diagram](#3-architecture--workflow-diagram)
4. [Module-by-Module Code Explanation](#4-module-by-module-code-explanation)
   - [A. Streamlit Web Dashboard (`app_ui.py`)](#a-streamlit-web-dashboard-app_uipy)
   - [B. LangGraph Engine (`graph/`)](#b-langgraph-engine-graph)
   - [C. Core RAG Calculation Engine (`core/`)](#c-core-rag-calculation-engine-core)
   - [D. Domain Models (`models/`)](#d-domain-models-models)
   - [E. Narrative, Reports & PowerPoint (`reports/`)](#e-narrative-reports--powerpoint-reports)
   - [F. Configuration (`config/`)](#f-configuration-config)
   - [G. Utilities (`utils/`)](#g-utilities-utils)
   - [H. CLI Entry Point (`main.py`)](#h-cli-entry-point-mainpy)
   - [I. Testing Suite & Fixtures (`tests/`)](#i-testing-suite--fixtures-tests)
5. [The 5 RAG Signals & Scoring Methodology](#5-the-5-rag-signals--scoring-methodology)
6. [Why Rule-Based RAG is Source of Truth (Not LLM)](#6-why-rule-based-rag-is-source-of-truth-not-llm)
7. [Installation, Running & Testing Guide](#7-installation-running--testing-guide)

---

## 1. Project Purpose & Executive Problem

Leadership teams spend dozens of hours every week collecting status updates from Project Managers, reading messy spreadsheets, and manually assembling executive PowerPoint decks.

This project automates that end-to-end workflow:
1. **Reads Excel Project Plans (`.xlsx`)**: Parses Smartsheet/MS Project exports defensively without failing on missing data.
2. **Computes Deterministic RAG Health**: Evaluates 5 weighted business signals to calculate a 0–100 risk score and `GREEN`, `AMBER`, or `RED` status.
3. **Orchestrates Workflow with LangGraph**: Routes data through validation nodes, parallel signal branches, LLM narrative generators, quality review loops, and Human-In-The-Loop (HITL) approval gates.
4. **Interactive Streamlit Web Dashboard**: Drag-and-drop uploads, interactive status metrics, HITL sign-off buttons, and direct PPTX downloads.
5. **Produces Leadership Deliverables**: Generates weekly Markdown reports per project, a portfolio summary JSON, and an executive PowerPoint deck (`.pptx`).

---

## 2. LangGraph Core Concepts Explained

LangGraph transforms a rigid linear pipeline (`Function A -> Function B -> Function C`) into a stateful, event-driven graph:

### 1. State (`ProjectHealthState`)
- **WHAT**: A shared dictionary (using Python `TypedDict`) that travels through every node in the graph.
- **WHY**: Eliminates passing dozens of arguments between functions manually.
- **HOW**: Nodes return partial dictionary updates, which LangGraph automatically merges into state.
- **WHERE**: [`graph/state.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/graph/state.py).

### 2. Nodes
- **WHAT**: Isolated Python functions that perform one specific task (e.g. parse Excel, compute risk, generate narrative).
- **WHY**: Modularizes application logic so each step can be developed, tested, and maintained independently.
- **HOW**: Takes `state: ProjectHealthState` as input and returns updated keys.
- **WHERE**: [`graph/nodes.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/graph/nodes.py).

### 3. Edges
- **WHAT**: Connections between nodes defining the execution sequence.
- **WHY**: Establishes dependencies (e.g. `calculate_rag` must complete before `generate_reasoning`).
- **HOW**: Added via `builder.add_edge("node_a", "node_b")`.
- **WHERE**: [`graph/workflow.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/graph/workflow.py).

### 4. Conditional Edges
- **WHAT**: Dynamic decision routers (`if/else` functions) that inspect state fields and determine which node runs next.
- **WHY**: Enables validation routing, quality review retries, and human escalation gates.
- **HOW**: Added via `builder.add_conditional_edges("source_node", routing_function, path_map)`.
- **WHERE**: [`graph/edges.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/graph/edges.py).

---

## 3. Architecture & Workflow Diagram

```mermaid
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
```

---

## 4. Module-by-Module Code Explanation

### A. Streamlit Web Dashboard (`app_ui.py`)
- **Purpose**: Full-stack web frontend built using Streamlit.
- **Features**:
  - `1. Upload & Process`: Drag-and-drop `.xlsx` upload zone with real-time LangGraph node execution feedback.
  - `2. Portfolio Dashboard`: Executive status cards (🟢 GREEN, 🟡 AMBER, 🔴 RED), status distribution bar chart, and portfolio insights.
  - `3. Project Deep-Dive`: Per-project risk score metric, 5-signal scorecard table, and LLM explanation.
  - `4. HITL Approval Center`: Dedicated manager approval interface for high-risk RED status projects (`Approve` / `Reject` buttons).
  - `5. Downloads & Artifacts`: Browser download buttons for `.pptx` presentations, `.md` reports, and `.json` summaries.

---

### B. LangGraph Engine (`graph/`)

#### [`graph/state.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/graph/state.py)
Defines the `ProjectHealthState` TypedDict:
- `file_path`: Path to input `.xlsx` file.
- `project_data`: The parsed `ProjectData` object.
- `validation_status`: `"VALID"` or `"INVALID"`.
- `schedule_analysis`, `progress_analysis`, `risk_analysis`, `blocker_analysis`, `sentiment_analysis`: Output dictionaries from parallel signal nodes.
- `rag_result`: Computed `RAGResult` dataclass instance.
- `rag_score` & `rag_status`: Score (0-100) and color (`GREEN`/`AMBER`/`RED`).
- `reasoning`: Executive narrative text.
- `review_status` & `review_feedback`: Quality gate status (`"APPROVED"` / `"NEEDS_REVISION"`).
- `human_approval_status`: HITL status (`"APPROVED"` / `"REJECTED"`).

#### [`graph/nodes.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/graph/nodes.py)
Contains node functions that process state:
1. `load_project_data_node(state)`: Calls `excel_reader.read_project_plan(file_path)`.
2. `validate_project_data_node(state)`: Checks task list and project metadata.
3. `handle_validation_error_node(state)`: Writes error Markdown report if file is invalid.
4. `start_signal_analysis_node(state)`: Gateway node for fan-out to signal nodes.
5. `analyze_schedule_node`, `analyze_progress_node`, `analyze_risk_node`, `analyze_blockers_node`, `analyze_sentiment_node`: Evaluates signals concurrently.
6. `calculate_rag_node(state)`: Runs `rag_engine.evaluate()`.
7. `generate_reasoning_node(state)`: Calls `narrative.explain()` via Groq LLM or template fallback.
8. `review_health_status_node(state)`: Audits reasoning text for length and hard triggers.
9. `human_review_node(state)`: Approval gate for RED projects.
10. `generate_project_report_node(state)`: Writes weekly Markdown report.

#### [`graph/edges.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/graph/edges.py)
Contains conditional routing logic:
- `route_after_validation`: Returns `"valid"` or `"invalid"`.
- `route_after_review`: If quality review fails and retries remain, returns `"retry"`. If approved, returns `"red"` or `"normal"`.
- `route_after_human_review`: Returns `"approved"` or `"rejected"`.

#### [`graph/workflow.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/graph/workflow.py)
Assembles the StateGraph and compiles `app`.

---

### C. Core RAG Calculation Engine (`core/`)

#### [`core/excel_reader.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/core/excel_reader.py)
Reads `.xlsx` files defensively using `openpyxl`, parsing `Summary`, `Comments`, and Plan sheets.

#### [`core/signals.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/core/signals.py)
Computes 0-100 risk scores for the 5 signals and calculates progress gap.

#### [`core/rag_engine.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/core/rag_engine.py)
Calculates composite score $\sum (\text{Signal Score} \times \text{Weight})$ and enforces Hard Triggers.

#### [`core/phase_analysis.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/core/phase_analysis.py)
Groups tasks by phase/milestone.

---

### D. Domain Models (`models/`)

#### [`models/models.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/models/models.py)
Dataclasses: `Task`, `ProjectData`, `Signal`, `RAGResult`.

---

### E. Narrative, Reports & PowerPoint (`reports/`)

#### [`reports/narrative.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/reports/narrative.py) & [`reports/prompts.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/reports/prompts.py)
Generates executive reasoning via Groq LLM (`llama-3.1-8b-instant`) or template fallback.

#### [`reports/report_generator.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/reports/report_generator.py)
Renders weekly Markdown reports (`<project_name>_weekly_report.md`).

#### [`reports/portfolio_analyzer.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/reports/portfolio_analyzer.py)
Cross-project portfolio trend analysis and recommendation engine (`portfolio_summary.json`).

#### [`reports/presentation_generator.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/reports/presentation_generator.py)
Builds executive PowerPoint decks (`Executive_Portfolio_Health_Presentation.pptx`).

---

### F. Configuration (`config/`)

#### [`config/config.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/config/config.py) & [`config/constants.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/config/constants.py)
Signal weights, RAG cutoffs, scoring maps, keyword lists, and domain constants.

---

### G. Utilities (`utils/`)

#### [`utils/helpers.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/utils/helpers.py) & [`utils/logger.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/utils/logger.py)
Helper math functions and logging setup.

---

### H. CLI Entry Point (`main.py`)

CLI runner supporting `--folder`, `--files`, `--outdir`, and `--schedule`.

---

### I. Testing Suite & Fixtures (`tests/`)

#### [`tests/generate_fixtures.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/tests/generate_fixtures.py) & [`tests/test_graph.py`](file:///c:/Users/P.V.H.Shanmukha/OneDrive/Documents/Project%20Health%20Reporting%20Agent/tests/test_graph.py)
Automated test suite verifying 7 key graph scenarios.

---

## 5. The 5 RAG Signals & Scoring Methodology

| # | Signal | Weight | Formula & Description |
|---|---|---|---|
| 1 | **Schedule Health** | 40% | Smartsheet rollup flag: Green=0, Yellow=55, Red=100, missing=50 |
| 2 | **Progress vs. Time Elapsed** | 20% | $\text{Expected \%} = \frac{\text{Elapsed Days}}{\text{Total Days}} \times 100$; $\text{Score} = \text{Clamp}((\text{Expected} - \text{Actual}) \times 2.5, 0, 100)$ |
| 3 | **At-Risk Rating / On-Hold Tasks** | 15% | Tag (High=90, Med=55, Low=20) + 5 pts per on-hold task (max 100) |
| 4 | **Blockers** | 15% | $+15$ pts per overdue critical task + $+2$ pts per overdue task + $+4$ pts per negative comment |
| 5 | **Stakeholder Sentiment** | 10% | Keyword ratio scan across comments for negative vs positive terms |

---

## 6. Why Rule-Based RAG is Source of Truth (Not LLM)

- **Determinism & Explainability**: Enterprise executive decisions require 100% consistent, transparent scoring rules.
- **Role of LLM**: Used **only** to synthesize structured evidence into plain-English reasoning bullet points. It **never** decides RAG colors.
- **Graceful Fallback**: Automatically falls back to template-based explanation generation if `GROQ_API_KEY` is missing or API call fails.

---

## 7. Installation, Running & Testing Guide

### Installation
```bash
pip install -r requirements.txt
```

### Launch Interactive Streamlit Web UI
```bash
streamlit run app_ui.py
```

### Run CLI Pipeline
```bash
python main.py --folder project_plans --outdir outputs
```

### Run Automated Unit Test Suite
```bash
python -m unittest tests/test_graph.py
```
