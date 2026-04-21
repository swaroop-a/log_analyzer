"""
Fixer Agent — generates a minimal, safe code fix with a unified diff.

LangGraph node: "fixer"
Input state keys:  parsed_error, code_context, analysis, investigation
Output state keys: fix_result
"""

from __future__ import annotations

from dataclasses import dataclass

from llm.llm_client import LLMClient
from parser.log_parser import ParsedError
from agents.analyzer_agent import Analysis
from agents.investigator_agent import Investigation
from safety.safety_checker import is_safe
from utils.logger import get_logger

logger = get_logger()

_SYSTEM = """You are an expert Python engineer producing minimal, safe bug fixes.
Given error details and code context, output a JSON object with:
  - fix_description: short description of the change
  - fixed_code: the corrected code snippet (minimal change only)
  - diff: unified diff showing the change (use - for removed, + for added lines)
  - risk: one of ["low", "medium", "high"]
Rules:
  - Never remove authentication or validation logic
  - Never use eval/exec/os.system
  - Prefer safe alternatives (e.g., dict.get() over dict[key])
  - Keep changes minimal
Respond ONLY with valid JSON. No markdown fences."""


@dataclass
class FixResult:
    fix_description: str
    fixed_code: str
    diff: str
    risk: str
    safe: bool
    safety_reason: str = ""


def generate_fix(
    error: ParsedError,
    code_context: str,
    analysis: Analysis,
    investigation: Investigation,
    llm: LLMClient,
) -> FixResult:
    """Generate a fix and validate it through the safety layer."""
    prompt = (
        f"Error: {error.error_type}: {error.message}\n"
        f"File: {error.file}:{error.line}\n\n"
        f"Root cause: {investigation.root_cause}\n"
        f"Explanation: {analysis.explanation}\n\n"
        f"Code context:\n{code_context[:1500]}\n\n"
        "Generate the minimal fix. Output the JSON fix object."
    )
    raw = llm.chat(
        [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )
    logger.info(f"Fixer Agent Response: {raw}")

    import json, re
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
    try:
        data = json.loads(cleaned)
        fix_desc = data.get("fix_description", "")
        fixed_code = data.get("fixed_code", "")
        diff = data.get("diff", "")
        risk = data.get("risk", "medium")
    except json.JSONDecodeError:
        logger.info(f"Fixer JSON parse failed. Raw: {raw[:200]}")
        fix_desc = "Could not parse structured fix."
        fixed_code = raw[:300]
        diff = ""
        risk = "high"

    # Safety check
    combined = f"{fix_desc}\n{fixed_code}\n{diff}"
    safe, reason = is_safe(combined)

    return FixResult(
        fix_description=fix_desc,
        fixed_code=fixed_code,
        diff=diff,
        risk=risk,
        safe=safe,
        safety_reason=reason,
    )
