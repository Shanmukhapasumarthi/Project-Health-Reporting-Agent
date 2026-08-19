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
