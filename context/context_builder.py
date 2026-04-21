"""
Context builder — retrieves code snippets around an error location.

Priority system:
  P0 → exact line
  P1 → ±20 lines
  P2 → logical block (AST)
  P3 → enclosing function
  P4 → enclosing class
  P5 → full file
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from config import TOKEN_BUDGET
from utils.ast_utils import (
    extract_lines,
    find_enclosing_class,
    find_enclosing_function,
    get_logical_block,
)
from utils.file_utils import count_tokens
from utils.logger import get_logger
import ast

logger = get_logger("context_builder")


def build_context(
    file_path: str,
    line_no: int,
    token_budget: int = TOKEN_BUDGET,
) -> str:
    """
    Progressively expand code context around `line_no` in `file_path`
    until the token budget is reached or the full file is included.

    Returns a formatted string with line numbers.
    """
    path = Path(file_path)
    if not path.exists():
        logger.info(f"Source file not found: {file_path}")
        return f"# Source file not found: {file_path}"

    source = path.read_text(encoding="utf-8")
    source_lines = source.splitlines(keepends=True)
    total_lines = len(source_lines)

    def format_snippet(start: int, end: int, label: str) -> str:
        snippet = extract_lines(source_lines, start, end)
        header = f"# [{label}] {file_path}  lines {start}–{end}\n"
        return header + snippet

    # P0 — exact line
    p0 = format_snippet(line_no, line_no, "P0:exact")
    if count_tokens(p0) >= token_budget:
        return p0

    # P1 — ±20 lines
    p1_start = max(1, line_no - 20)
    p1_end = min(total_lines, line_no + 20)
    p1 = format_snippet(p1_start, p1_end, "P1:±20lines")
    if count_tokens(p1) >= token_budget:
        return p1

    # P2 — logical block (AST)
    p2_start, p2_end = get_logical_block(source, line_no)
    p2 = format_snippet(p2_start, p2_end, "P2:logical_block")
    if count_tokens(p2) >= token_budget:
        return p2

    # P3 — enclosing function
    try:
        tree = ast.parse(source)
        fn = find_enclosing_function(tree, line_no)
        if fn:
            p3_start = fn.lineno
            p3_end = getattr(fn, "end_lineno", fn.lineno)
            p3 = format_snippet(p3_start, p3_end, "P3:function")
            if count_tokens(p3) >= token_budget:
                return p3
    except SyntaxError:
        pass

    # P4 — enclosing class
    try:
        tree = ast.parse(source)
        cls = find_enclosing_class(tree, line_no)
        if cls:
            p4_start = cls.lineno
            p4_end = getattr(cls, "end_lineno", cls.lineno)
            p4 = format_snippet(p4_start, p4_end, "P4:class")
            if count_tokens(p4) >= token_budget:
                return p4
    except SyntaxError:
        pass

    # P5 — full file
    p5 = format_snippet(1, total_lines, "P5:full_file")
    return p5
