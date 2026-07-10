"""
prompts.py
----------
LLM prompt templates, kept separate from narrative.py so the prompt can be
iterated on (or A/B tested) without touching the calling logic.
"""


def weekly_explanation_prompt(project_name: str, rag) -> str:
    signal_summary = "\n".join(
        f"- {s.name} (weight {s.weight:.0%}, risk score {s.score:.0f}/100, "
        f"data available: {s.available}): {s.evidence}"
        for s in rag.signals
    )
    return f"""You are a professional-services PMO analyst writing a weekly status
note for a VP. Project: {project_name}
Overall RAG status: {rag.status} (composite risk score {rag.score}/100)
Hard trigger: {rag.hard_trigger or 'none'}

Underlying signals:
{signal_summary}

Write 3-5 short bullet points in plain English explaining WHY the project has
this status. Be concrete (use the numbers given). Do not repeat the RAG color
in every bullet. No preamble, no markdown headers, bullets only."""
