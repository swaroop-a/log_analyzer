"""
Validator Agent — lints and statically validates the proposed fix.

LangGraph node: "validator"
Input state keys:  fix_result, parsed_error
Output state keys: validation
"""

from __future__ import annotations

import ast
import tempfile
import os
from dataclasses import dataclass, field

from agents.fixer_agent import FixResult
from utils.logger import get_logger

logger = get_logger()


@dataclass
class Validation:
    passed: bool
    issues: list[str] = field(default_factory=list)
    lint_output: str = ""


def validate(fix_result: FixResult) -> Validation:
    """
    Run static validation on the proposed fix:
    1. AST parse check (syntax valid?)
    2. Basic lint simulation via pyflakes (if available)
    """
    issues: list[str] = []
    lint_output = ""

    code = fix_result.fixed_code.strip()
    if not code:
        return Validation(passed=False, issues=["No code to validate."])

    # 1. AST syntax check
    try:
        ast.parse(code)
    except SyntaxError as e:
        issues.append(f"SyntaxError: {e}")
        return Validation(passed=False, issues=issues)

    # 2. Safety re-check
    if not fix_result.safe:
        issues.append(f"Safety check failed: {fix_result.safety_reason}")
        return Validation(passed=False, issues=issues)

    # 3. Pyflakes lint (best-effort)
    try:
        import pyflakes.api as pyflakes_api
        import pyflakes.reporter

        class _Collector:
            def __init__(self):
                self.messages: list[str] = []

            def unexpectedError(self, filename, msg):
                self.messages.append(f"Unexpected: {msg}")

            def syntaxError(self, filename, msg, lineno, offset, text):
                self.messages.append(f"SyntaxError at line {lineno}: {msg}")

            def flake(self, message):
                self.messages.append(str(message))

        collector = _Collector()

        with tempfile.NamedTemporaryFile(
            suffix=".py", mode="w", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(code)
            tmp_path = tmp.name

        try:
            pyflakes_api.check(code, filename="<fix>", reporter=collector)
        finally:
            os.unlink(tmp_path)

        lint_output = "\n".join(collector.messages)
        if collector.messages:
            # Treat warnings as non-blocking, errors as blocking
            blocking = [m for m in collector.messages if "Error" in m or "undefined" in m.lower()]
            if blocking:
                issues.extend(blocking)

    except ImportError:
        lint_output = "pyflakes not available; skipping lint."
        logger.info("pyflakes not installed; skipping lint step")

    passed = len(issues) == 0
    logger.info(f"Validation result: {'passed' if passed else 'failed'}; issues: {issues}")
    return Validation(passed=passed, issues=issues, lint_output=lint_output)
