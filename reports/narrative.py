"""
narrative.py
------------
Turns a RAGResult into plain-English reasoning.

Two modes:
  1. LLM mode (preferred): if GROQ_API_KEY is set, sends the structured
     signal evidence to Groq (model name from config.py, matching the
     project's established default LLM stack) and asks it to write a tight,
     leadership-ready explanation. The LLM is only ever asked to explain a
     decision that the rule-based rag_engine already made — it never
     decides the RAG status itself.
  2. Template mode (fallback, always works offline): deterministically
     assembles the same evidence into readable bullet points. This is what
     runs in this sandbox / any environment without a Groq key, and is why
     the agent never crashes or goes silent just because an API key isn't set.
"""

from __future__ import annotations
import os

from config import config as cfg
from utils.logger import get_logger
from reports.prompts import weekly_explanation_prompt

log = get_logger("narrative")


def _template_explanation(project_name: str, rag) -> str:
    lines = []
    if rag.hard_trigger:
        lines.append(f"⚠ Escalation trigger: {rag.hard_trigger}")
    ranked = sorted(rag.signals, key=lambda s: s.score * s.weight, reverse=True)
    for s in ranked:
        if s.score < 15 and s.available:
            continue  # don't clutter the explanation with clearly healthy signals
        prefix = "" if s.available else "[data unavailable] "
        lines.append(f"• {prefix}{s.evidence}")
    if not lines:
        lines.append("• All tracked signals are within healthy range.")
    return "\n".join(lines)


def _llm_explanation(project_name: str, rag) -> str | None:
    api_key = os.environ.get(cfg.GROQ_API_KEY_ENV_VAR)
    if not api_key:
        return None
    try:
        from groq import Groq  # pip install groq
    except ImportError:
        log.info("GROQ_API_KEY set but 'groq' package not installed; using template fallback.")
        return None

    prompt = weekly_explanation_prompt(project_name, rag)
    try:
        client = Groq(api_key=api_key)
        resp = client.chat.completions.create(
            model=cfg.GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=cfg.GROQ_TEMPERATURE,
            max_tokens=cfg.GROQ_MAX_TOKENS,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        log.warning(f"Groq call failed ({e}); falling back to template explanation.")
        return None  # graceful fallback, never let an API hiccup break the report


def explain(project_name: str, rag) -> str:
    llm_text = _llm_explanation(project_name, rag)
    if llm_text:
        return llm_text
    return _template_explanation(project_name, rag)
