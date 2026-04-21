"""
LangGraph multi-agent pipeline for the AI Log Analyzer.

Graph nodes:
  planner → investigator → analyzer → fixer → validator

State flows through each node, accumulating results.
"""

from __future__ import annotations

from typing import TypedDict, Optional, Any
from dataclasses import asdict

from langgraph.graph import StateGraph, END

from llm.llm_client import LLMClient, get_llm_client
from parser.log_parser import ParsedError
from context.context_builder import build_context
from intelligence.error_classifier import needs_codebase_access
from cache.cache_manager import (
    generate_error_signature,
    get_cached_fix,
    store_fix,
    is_fix_applied,
)
from agents.planner_agent import plan, Plan
from agents.investigator_agent import investigate, Investigation
from agents.analyzer_agent import analyze, Analysis
from agents.fixer_agent import generate_fix, FixResult
from agents.validator_agent import validate, Validation
from utils.logger import get_logger

logger = get_logger()


# ---------------------------------------------------------------------------
# LangGraph State
# ---------------------------------------------------------------------------

class PipelineState(TypedDict, total=False):
    # Inputs
    parsed_error: ParsedError
    llm: LLMClient
    allowed_types: Optional[list[str]]

    # Intermediate
    code_context: str
    plan: Plan
    investigation: Investigation
    analysis: Analysis
    fix_result: FixResult
    validation: Validation
    cached: bool
    skipped: bool
    skip_reason: str

    # Final output
    output: dict[str, Any]


# ---------------------------------------------------------------------------
# Node: context_retriever
# ---------------------------------------------------------------------------

def node_context_retriever(state: PipelineState) -> PipelineState:
    error: ParsedError = state["parsed_error"]
    logger.info(f"Retrieving code context for {error.file}:{error.line}")

    if needs_codebase_access(error) and error.file and error.line:
        context = build_context(error.file, error.line)
    else:
        context = "\n".join(error.stack_trace[-20:])

    return {**state, "code_context": context}


# ---------------------------------------------------------------------------
# Node: cache_check
# ---------------------------------------------------------------------------

def node_cache_check(state: PipelineState) -> PipelineState:
    error: ParsedError = state["parsed_error"]
    context: str = state.get("code_context", "")

    sig = generate_error_signature(error.error_type, error.message, context)
    cached_entry = get_cached_fix(sig)

    if cached_entry:
        # Check if already applied
        try:
            from pathlib import Path
            file_content = Path(error.file).read_text() if error.file else ""
        except (FileNotFoundError, OSError):
            file_content = ""

        if is_fix_applied(file_content, cached_entry.get("fix", "")):
            logger.info(f"Cache hit but fix already applied for sig={sig}. Re-analyzing without cache.")
            return {**state, "cached": False}

        logger.info(f"Cache hit for sig={sig}. Using cached fix.")
        output = _build_output(error, cached_entry["fix"], cached_entry["patch"], 0.9, "low", from_cache=True)
        return {**state, "cached": True, "output": output}

    logger.info(f"Cache miss for sig={sig}. Proceeding with analysis.")
    return {**state, "cached": False}


# ---------------------------------------------------------------------------
# Node: planner
# ---------------------------------------------------------------------------

def node_planner(state: PipelineState) -> PipelineState:
    if state.get("cached"):
        return state
    logger.info("Planning investigation")
    p = plan(state["parsed_error"], state.get("code_context", ""), state["llm"])
    return {**state, "plan": p}


# ---------------------------------------------------------------------------
# Node: investigator
# ---------------------------------------------------------------------------

def node_investigator(state: PipelineState) -> PipelineState:
    if state.get("cached"):
        return state

    logger.info("Investigating error")
    inv = investigate(
        state["parsed_error"],
        state.get("code_context", ""),
        state["plan"],
        state["llm"],
    )
    return {**state, "investigation": inv}


# ---------------------------------------------------------------------------
# Node: analyzer
# ---------------------------------------------------------------------------

def node_analyzer(state: PipelineState) -> PipelineState:
    if state.get("cached"):
        return state

    logger.info("Analyzing root cause")
    anl = analyze(
        state["parsed_error"],
        state.get("code_context", ""),
        state["investigation"],
        state["llm"],
    )
    return {**state, "analysis": anl}


# ---------------------------------------------------------------------------
# Node: fixer
# ---------------------------------------------------------------------------

def node_fixer(state: PipelineState) -> PipelineState:
    if state.get("cached"):
        return state

    logger.info("Generating fix")
    fx = generate_fix(
        state["parsed_error"],
        state.get("code_context", ""),
        state["analysis"],
        state["investigation"],
        state["llm"],
    )
    return {**state, "fix_result": fx}


# ---------------------------------------------------------------------------
# Node: validator
# ---------------------------------------------------------------------------

def node_validator(state: PipelineState) -> PipelineState:
    if state.get("cached"):
        return state

    logger.info("Validating fix")
    val = validate(state["fix_result"])
    return {**state, "validation": val}


# ---------------------------------------------------------------------------
# Node: output_builder
# ---------------------------------------------------------------------------

def node_output_builder(state: PipelineState) -> PipelineState:
    if state.get("cached"):
        return state  # output already set

    error: ParsedError = state["parsed_error"]
    fix_result: FixResult = state.get("fix_result") or FixResult("", "", "", "high", False)
    investigation: Investigation = state.get("investigation") or Investigation("Unknown", [], [], 0.0)
    analysis: Analysis = state.get("analysis") or Analysis("", "", "", "")
    validation: Validation = state.get("validation") or Validation(False)
    context = state.get("code_context", "")

    # Persist to cache
    sig = generate_error_signature(error.error_type, error.message, context)
    if fix_result.safe and validation.passed:
        store_fix(sig, error.error_type, error.file, fix_result.fixed_code, fix_result.diff)

    output = _build_output(
        error,
        fix_result.fixed_code,
        fix_result.diff,
        investigation.confidence,
        fix_result.risk,
        root_cause=investigation.root_cause,
        explanation=analysis.explanation,
        prevention=analysis.prevention,
        validation_passed=validation.passed,
        validation_issues=validation.issues,
        safe=fix_result.safe,
        safety_reason=fix_result.safety_reason,
    )
    return {**state, "output": output}


def _build_output(
    error: ParsedError,
    fix: str,
    diff: str,
    confidence: float,
    risk: str,
    root_cause: str = "",
    explanation: str = "",
    prevention: str = "",
    validation_passed: bool = True,
    validation_issues: list[str] | None = None,
    safe: bool = True,
    safety_reason: str = "",
    from_cache: bool = False,
) -> dict[str, Any]:
    return {
        "error": f"{error.error_type}: {error.message}",
        "file": error.file,
        "line": error.line,
        "root_cause": root_cause,
        "explanation": explanation,
        "prevention": prevention,
        "fix": fix,
        "diff": diff,
        "confidence": round(confidence, 2),
        "risk": risk,
        "safe": safe,
        "safety_reason": safety_reason,
        "validation_passed": validation_passed,
        "validation_issues": validation_issues or [],
        "from_cache": from_cache,
    }


# ---------------------------------------------------------------------------
# Conditional edge: skip rest if cached
# ---------------------------------------------------------------------------

def route_after_cache(state: PipelineState) -> str:
    if state.get("cached"):
        return "output_builder"
    return "planner"


# ---------------------------------------------------------------------------
# Build the LangGraph
# ---------------------------------------------------------------------------

def build_graph() -> StateGraph:
    g = StateGraph(PipelineState)

    g.add_node("context_retriever", node_context_retriever)
    g.add_node("cache_check", node_cache_check)
    g.add_node("planner", node_planner)
    g.add_node("investigator", node_investigator)
    g.add_node("analyzer", node_analyzer)
    g.add_node("fixer", node_fixer)
    g.add_node("validator", node_validator)
    g.add_node("output_builder", node_output_builder)

    g.set_entry_point("context_retriever")
    g.add_edge("context_retriever", "cache_check")
    g.add_conditional_edges("cache_check", route_after_cache, {
        "planner": "planner",
        "output_builder": "output_builder",
    })
    g.add_edge("planner", "investigator")
    g.add_edge("investigator", "analyzer")
    g.add_edge("analyzer", "fixer")
    g.add_edge("fixer", "validator")
    g.add_edge("validator", "output_builder")
    g.add_edge("output_builder", END)

    return g.compile()


def run_pipeline(
    parsed_error: ParsedError,
    llm: LLMClient | None = None,
) -> dict[str, Any]:
    """
    Run the full multi-agent LangGraph pipeline for a single parsed error.
    Returns the final output dict.
    """
    if llm is None:
        llm = get_llm_client()

    graph = build_graph()
    initial_state: PipelineState = {
        "parsed_error": parsed_error,
        "llm": llm,
        "code_context": "",
        "cached": False,
    }
    final_state = graph.invoke(initial_state)
    return final_state.get("output", {})
