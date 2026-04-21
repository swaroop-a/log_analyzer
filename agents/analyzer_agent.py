"""
Analyzer Agent — synthesizes root cause + explanation from investigation.

LangGraph node: "analyzer"
Input state keys:  parsed_error, code_context, investigation
Output state keys: analysis
"""

from __future__ import annotations

from dataclasses import dataclass

from llm.llm_client import LLMClient
from parser.log_parser import ParsedError
from agents.investigator_agent import Investigation
from utils.logger import get_logger

logger = get_logger()

_SYSTEM = """You are a principal engineer writing a technical post-mortem analysis.
Given an error investigation, produce a JSON object with:
  - summary: 1-2 sentence human-readable summary
  - explanation: detailed paragraph explaining why this error occurred
  - impact: likely impact on system/users
  - prevention: how to prevent this class of error in future
Respond ONLY with valid JSON. No markdown fences."""


@dataclass
class Analysis:
    summary: str
    explanation: str
    impact: str
    prevention: str


def analyze(
    error: ParsedError,
    code_context: str,
    investigation: Investigation,
    llm: LLMClient,
) -> Analysis:
    """Produce a full analysis from the investigation results."""
    prompt = (
        f"Error: {error.error_type}: {error.message}\n"
        f"Root cause: {investigation.root_cause}\n"
        f"Contributing factors: {', '.join(investigation.contributing_factors)}\n"
        f"Affected variables: {', '.join(investigation.affected_variables)}\n"
        f"Confidence: {investigation.confidence}\n\n"
        f"Code context:\n{code_context[:800]}\n\n"
        "Output the JSON analysis."
    )
    raw = llm.chat(
        [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )
    logger.info(f"Analyzer Agent Response: {raw}")

    import json, re
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
    try:
        data = json.loads(cleaned)
        return Analysis(
            summary=data.get("summary", ""),
            explanation=data.get("explanation", ""),
            impact=data.get("impact", ""),
            prevention=data.get("prevention", ""),
        )
    except json.JSONDecodeError:
        logger.info(f"Analyzer JSON parse failed. Raw: {raw[:200]}")
        return Analysis(
            summary=investigation.root_cause[:200],
            explanation=raw[:500],
            impact="Unknown",
            prevention="Review error and add defensive checks.",
        )
