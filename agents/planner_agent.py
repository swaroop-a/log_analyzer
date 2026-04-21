"""
Planner Agent — decides the analysis plan for a parsed error.

LangGraph node: "planner"
Input state keys:  parsed_error, code_context
Output state keys: plan
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from llm.llm_client import LLMClient
from parser.log_parser import ParsedError
from utils.logger import get_logger

logger = get_logger()

_SYSTEM = """You are a senior debugging planner.
Given an error report, output a concise JSON plan with keys:
  - strategy: one of ["direct_fix", "investigate_context", "request_more_info"]
  - rationale: short explanation (1-2 sentences)
  - steps: list of investigation steps (max 4)
Respond ONLY with valid JSON. No markdown fences."""


@dataclass
class Plan:
    strategy: str
    rationale: str
    steps: list[str]


def plan(
    error: ParsedError,
    code_context: str,
    llm: LLMClient,
) -> Plan:
    """Produce an investigation plan via the LLM."""
    prompt = (
        f"Error type: {error.error_type}\n"
        f"Message: {error.message}\n"
        f"File: {error.file}:{error.line}\n\n"
        f"Code context:\n{code_context[:800]}\n\n"
        "Output the JSON plan."
    )
    raw = llm.chat(
        [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )

    logger.info(f"Planner Agent Response: {raw}")

    import json, re
    # Strip markdown fences if present
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
    try:
        data = json.loads(cleaned)
        return Plan(
            strategy=data.get("strategy", "direct_fix"),
            rationale=data.get("rationale", ""),
            steps=data.get("steps", []),
        )
    except (json.JSONDecodeError, KeyError):
        logger.info(f"Planner JSON parse failed, using defaults. Raw: {raw[:200]}")
        return Plan(
            strategy="direct_fix",
            rationale="Could not parse plan; defaulting to direct fix.",
            steps=["Inspect error location", "Propose minimal fix"],
        )
