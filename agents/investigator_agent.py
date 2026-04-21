"""
Investigator Agent — deep-dives into the error and its context.

LangGraph node: "investigator"
Input state keys:  parsed_error, code_context, plan
Output state keys: investigation
"""

from __future__ import annotations

from dataclasses import dataclass

from llm.llm_client import LLMClient
from parser.log_parser import ParsedError
from agents.planner_agent import Plan
from utils.logger import get_logger

logger = get_logger()

_SYSTEM = """You are an expert Python debugger performing root-cause investigation.
Analyze the error, the code context, and the plan steps.
Output a JSON object with:
  - root_cause: precise technical description
  - contributing_factors: list of strings
  - affected_variables: list of variable/attr names involved
  - confidence: float 0.0-1.0
Respond ONLY with valid JSON. No markdown fences."""


@dataclass
class Investigation:
    root_cause: str
    contributing_factors: list[str]
    affected_variables: list[str]
    confidence: float


def investigate(
    error: ParsedError,
    code_context: str,
    plan: Plan,
    llm: LLMClient,
) -> Investigation:
    """Run deep investigation using the plan steps as guidance."""
    steps_text = "\n".join(f"- {s}" for s in plan.steps)
    stack_text = "\n".join(error.stack_trace[-10:])

    prompt = (
        f"Error type: {error.error_type}\n"
        f"Message: {error.message}\n"
        f"File: {error.file}:{error.line}\n\n"
        f"Stack trace:\n{stack_text}\n\n"
        f"Code context:\n{code_context[:1200]}\n\n"
        f"Investigation steps:\n{steps_text}\n\n"
        "Output the JSON investigation."
    )
    raw = llm.chat(
        [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )
    logger.info(f"Investigator Agent Response: {raw}")

    import json, re
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
    try:
        data = json.loads(cleaned)
        return Investigation(
            root_cause=data.get("root_cause", "Unknown"),
            contributing_factors=data.get("contributing_factors", []),
            affected_variables=data.get("affected_variables", []),
            confidence=float(data.get("confidence", 0.5)),
        )
    except (json.JSONDecodeError, ValueError):
        logger.info(f"Investigator JSON parse failed. Raw: {raw[:200]}")
        return Investigation(
            root_cause=raw[:500],
            contributing_factors=[],
            affected_variables=[],
            confidence=0.4,
        )
