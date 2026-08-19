from __future__ import annotations
import os
import json
import tempfile
import datetime as dt
import streamlit as st

from graph.workflow import run_project_graph, state_to_project_result
from reports.portfolio_analyzer import analyze_portfolio, ProjectResult
from reports.presentation_generator import generate_presentation
from config.constants import STATUS_EMOJI, STATUS_COLOR_HEX
from config import config as cfg

# Page Configuration
st.set_page_config(
    page_title="Project Health Reporting Agent (LangGraph)",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for Executive Styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #64748B;
        margin-bottom: 1.5rem;
    }
    .metric-card {
        background-color: #F8FAFC;
        border-radius: 10px;
        padding: 1.2rem;
        border: 1px solid #E2E8F0;
        text-align: center;
    }
    .status-green { color: #1E7A3E; font-weight: 700; }
    .status-amber { color: #B8720A; font-weight: 700; }
    .status-red { color: #B3261E; font-weight: 700; }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    if "processed_states" not in st.session_state:
        st.session_state.processed_states = []
    if "results" not in st.session_state:
        st.session_state.results = []
    if "portfolio_analysis" not in st.session_state:
        st.session_state.portfolio_analysis = None
    if "summary_path" not in st.session_state:
        st.session_state.summary_path = None
    if "pptx_path" not in st.session_state:
        st.session_state.pptx_path = None
    if "hitl_decisions" not in st.session_state:
        st.session_state.hitl_decisions = {}


def process_uploaded_files(uploaded_files, outdir: str = "outputs"):
    st.session_state.processed_states = []
    st.session_state.results = []
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    total_files = len(uploaded_files)
    temp_dir = tempfile.mkdtemp()
    
    for idx, uploaded_file in enumerate(uploaded_files):
        status_text.markdown(f"**[LangGraph Engine]** Processing `{uploaded_file.name}` ({idx+1}/{total_files})...")
        
        # Save temp file
        file_path = os.path.join(temp_dir, uploaded_file.name)
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        # Execute LangGraph
        state = run_project_graph(file_path, outdir=outdir)
        st.session_state.processed_states.append(state)
        
        res = state_to_project_result(state)
        if res:
            st.session_state.results.append(res)
            
        progress_bar.progress((idx + 1) / total_files)
    
    status_text.success(f"LangGraph execution complete for {total_files} project(s)!")
    
    # Portfolio Analysis
    if st.session_state.results:
        os.makedirs(outdir, exist_ok=True)
        analysis = analyze_portfolio(st.session_state.results)
        st.session_state.portfolio_analysis = analysis
        
        # PPTX presentation
        pptx_path = os.path.join(outdir, cfg.PRESENTATION_FILENAME)
        generate_presentation(analysis, st.session_state.results, pptx_path)
        st.session_state.pptx_path = pptx_path
        
        # JSON summary
        summary_path = os.path.join(outdir, cfg.PORTFOLIO_SUMMARY_FILENAME)
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump({
                "portfolio": {
                    "project_count": analysis.project_count,
                    "status_counts": analysis.status_counts,
                    "avg_score": analysis.avg_score,
                    "avg_pct_complete": analysis.avg_pct_complete,
                    "sample_size_caveat": analysis.sample_size_caveat,
                    "insights": analysis.insights,
                    "recommendations": analysis.recommendations,
                },
                "projects": [r.__dict__ for r in st.session_state.results],
            }, f, indent=2, default=str)
        st.session_state.summary_path = summary_path


def main():
    init_session_state()

    # Sidebar Header
    st.sidebar.image("https://img.icons8.com/color/96/project-management.png", width=64)
    st.sidebar.title("Navigation")
    
    mode = st.sidebar.radio(
        "Select Mode:",
        ["1. Upload & Process", "2. Portfolio Dashboard", "3. Project Deep-Dive", "4. HITL Approval Center", "5. Downloads & Artifacts"]
    )
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### LangGraph Orchestrator")
    st.sidebar.info("State Machine: `StateGraph`\nNodes: 14\nParallel Signal Fan-Out: Enabled\nHITL Gate: Active")

    # Main Header
    st.markdown('<div class="main-header">Project Health Reporting Agent</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Powered by LangGraph • Groq LLM Narrative Engine • Deterministic RAG</div>', unsafe_allow_html=True)

    # 1. Upload & Process Mode
    if mode == "1. Upload & Process":
        st.header("Upload Project Plans (.xlsx)")
        st.markdown("Upload one or more Smartsheet or MS Project Excel exports to execute the **LangGraph processing workflow**.")
        
        uploaded_files = st.file_uploader("Choose Excel files", type=["xlsx"], accept_multiple_files=True)
        
        col1, col2 = st.columns([1, 4])
        with col1:
            run_btn = st.button("🚀 Run LangGraph Workflow", use_container_width=True, type="primary")
            
        if run_btn:
            if uploaded_files:
                with st.spinner("Executing LangGraph State Graph..."):
                    process_uploaded_files(uploaded_files)
                st.rerun()
            else:
                st.warning("Please upload at least one .xlsx project plan file.")

        # Display Quick Status of existing sample files
        if os.path.exists("project_plans"):
            existing_files = [f for f in os.listdir("project_plans") if f.endswith(".xlsx")]
            if existing_files:
                st.markdown("---")
                st.subheader("Or Process Existing Sample Fixtures")
                st.write(f"Found {len(existing_files)} sample project plans in `project_plans/`:")
                for ef in existing_files:
                    st.text(f"• project_plans/{ef}")
                if st.button("⚡ Run Sample Fixtures"):
                    class SampleFile:
                        def __init__(self, path):
                            self.name = os.path.basename(path)
                            self.path = path
                        def getbuffer(self):
                            with open(self.path, "rb") as f:
                                return f.read()
                    
                    samples = [SampleFile(os.path.join("project_plans", ef)) for ef in existing_files]
                    process_uploaded_files(samples)
                    st.rerun()

    # 2. Portfolio Dashboard Mode
    elif mode == "2. Portfolio Dashboard":
        st.header("Executive Portfolio Dashboard")
        
        if not st.session_state.results:
            st.info("No projects processed yet. Please go to **1. Upload & Process** to run analysis.")
            return

        analysis = st.session_state.portfolio_analysis
        
        # Summary Metrics
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("Total Projects", len(st.session_state.results))
        with c2:
            green_cnt = analysis.status_counts.get("GREEN", 0)
            st.metric("🟢 Green Projects", green_cnt)
        with c3:
            amber_cnt = analysis.status_counts.get("AMBER", 0)
            st.metric("🟡 Amber Projects", amber_cnt)
        with c4:
            red_cnt = analysis.status_counts.get("RED", 0)
            st.metric("🔴 Red Projects", red_cnt)

        st.markdown("---")
        
        col_left, col_right = st.columns([1, 1])
        
        with col_left:
            st.subheader("Portfolio Status Distribution")
            status_data = {"Status": ["GREEN", "AMBER", "RED"], "Count": [green_cnt, amber_cnt, red_cnt]}
            st.bar_chart(status_data, x="Status", y="Count")
            
        with col_right:
            st.subheader("Key Portfolio Insights")
            for insight in analysis.insights:
                st.info(f"💡 {insight}")

        st.markdown("---")
        st.subheader("Actionable Leadership Recommendations")
        for rec in analysis.recommendations:
            st.warning(f"🎯 {rec}")

    # 3. Project Deep-Dive Mode
    elif mode == "3. Project Deep-Dive":
        st.header("Project Health Deep-Dive")
        
        if not st.session_state.processed_states:
            st.info("No projects processed yet. Please run an analysis first.")
            return

        project_names = [
            s.get("project_data").project_name if s.get("project_data") else "Unnamed"
            for s in st.session_state.processed_states
        ]
        selected_idx = st.selectbox("Select a Project:", range(len(project_names)), format_func=lambda i: project_names[i])
        
        state = st.session_state.processed_states[selected_idx]
        p = state.get("project_data")
        rag = state.get("rag_result")
        
        if not p or not rag:
            st.error("Error loading state details for this project.")
            return

        col_a, col_b, col_c = st.columns(3)
        with col_a:
            st.markdown(f"### Status: {STATUS_EMOJI.get(rag.status, '')} {rag.status}")
            st.write(f"**Project Manager:** {p.project_manager or 'N/A'}")
        with col_b:
            st.metric("Composite Risk Score", f"{rag.score}/100")
            st.write(f"**Overall Completion:** {p.pct_complete if p.pct_complete is not None else 'n/a'}%")
        with col_c:
            st.write(f"**Hard Trigger:** {rag.hard_trigger or 'None'}")
            st.write(f"**Validation Status:** {state.get('validation_status')}")

        st.markdown("---")
        st.subheader("Executive Reasoning (LLM / Template)")
        st.success(state.get("reasoning", "No reasoning generated."))

        st.markdown("---")
        st.subheader("Signal Scorecard (5 Weighted RAG Signals)")
        
        sig_data = [
            {
                "Signal Name": s["name"],
                "Weight": f"{s['weight']:.0%}",
                "Risk Score": f"{s['score']:.0f}/100",
                "Data Available": "Yes" if s["available"] else "No (Fallback Used)",
                "Evidence": s["evidence"],
            }
            for s in state.get("signals_detail", [])
        ]
        st.table(sig_data)

    # 4. HITL Approval Center Mode
    elif mode == "4. HITL Approval Center":
        st.header("Human-In-The-Loop (HITL) Escalation Center")
        st.markdown("LangGraph pauses execution for high-risk **🔴 RED** status projects to allow manual PMO review and sign-off.")
        
        red_states = [s for s in st.session_state.processed_states if s.get("rag_status") == "RED"]
        
        if not red_states:
            st.success("🎉 No RED status projects currently requiring HITL escalation approval!")
            return

        for idx, state in enumerate(red_states):
            p = state.get("project_data")
            pname = p.project_name if p else f"Project #{idx+1}"
            
            with st.expander(f"🔴 ESCALATION REVIEW: {pname} (Score: {state.get('rag_score')}/100)", expanded=True):
                st.markdown(f"**Hard Trigger:** {state.get('hard_trigger') or 'High Composite Score'}")
                st.markdown(f"**Generated Reasoning:**\n\n{state.get('reasoning')}")
                
                decision_key = f"hitl_{pname}"
                current_decision = st.session_state.hitl_decisions.get(decision_key, state.get("human_approval_status", "PENDING"))
                
                st.write(f"**Current HITL Status:** `{current_decision}`")
                
                c_btn1, c_btn2 = st.columns([1, 1])
                with c_btn1:
                    if st.button(f"✅ Approve Report ({pname})", key=f"app_{idx}"):
                        st.session_state.hitl_decisions[decision_key] = "APPROVED"
                        st.success(f"Report for '{pname}' approved!")
                        st.rerun()
                with c_btn2:
                    if st.button(f"❌ Reject / Request Revision ({pname})", key=f"rej_{idx}"):
                        st.session_state.hitl_decisions[decision_key] = "REJECTED"
                        st.warning(f"Report for '{pname}' flagged for revision!")
                        st.rerun()

    # 5. Downloads & Artifacts Mode
    elif mode == "5. Downloads & Artifacts":
        st.header("Deliverables & Download Center")
        st.markdown("Download generated executive artifacts directly from your browser.")
        
        outdir = "outputs"
        if not os.path.exists(outdir):
            st.info("No outputs directory found yet.")
            return

        files = os.listdir(outdir)
        if not files:
            st.info("No generated files available in `outputs/`.")
            return

        st.subheader("Available Generated Artifacts")
        for fn in sorted(files):
            fp = os.path.join(outdir, fn)
            with open(fp, "rb") as f:
                btn_data = f.read()
            
            col1, col2 = st.columns([3, 1])
            with col1:
                st.write(f"📄 `{fn}` ({os.path.getsize(fp)} bytes)")
            with col2:
                st.download_button(
                    label=f"Download {fn.split('.')[-1].upper()}",
                    data=btn_data,
                    file_name=fn,
                    mime="application/octet-stream" if fn.endswith(".pptx") else "text/markdown" if fn.endswith(".md") else "application/json",
                    key=f"dl_{fn}"
                )


if __name__ == "__main__":
    main()
