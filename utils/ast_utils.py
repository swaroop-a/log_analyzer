"""AST-based code context extraction utilities."""

import ast
from typing import Optional


def find_enclosing_function(tree: ast.AST, lineno: int) -> Optional[ast.FunctionDef]:
    """Return the innermost function/method that contains the given line."""
    best: Optional[ast.FunctionDef] = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start = node.lineno
            end = getattr(node, "end_lineno", node.lineno)
            if start <= lineno <= end:
                if best is None or (node.lineno > best.lineno):
                    best = node  # type: ignore[assignment]
    return best


def find_enclosing_class(tree: ast.AST, lineno: int) -> Optional[ast.ClassDef]:
    """Return the innermost class that contains the given line."""
    best: Optional[ast.ClassDef] = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            start = node.lineno
            end = getattr(node, "end_lineno", node.lineno)
            if start <= lineno <= end:
                if best is None or (node.lineno > best.lineno):
                    best = node
    return best


def extract_lines(source_lines: list[str], start: int, end: int) -> str:
    """Extract 1-indexed lines from source."""
    start = max(1, start)
    end = min(len(source_lines), end)
    return "".join(source_lines[start - 1 : end])


def get_logical_block(source: str, lineno: int) -> tuple[int, int]:
    """
    Use AST to find the tightest logical block (function or class) around lineno.
    Returns (start_line, end_line) 1-indexed.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return (max(1, lineno - 10), lineno + 10)

    fn = find_enclosing_function(tree, lineno)
    if fn:
        return (fn.lineno, getattr(fn, "end_lineno", fn.lineno))

    cls = find_enclosing_class(tree, lineno)
    if cls:
        return (cls.lineno, getattr(cls, "end_lineno", cls.lineno))

    return (max(1, lineno - 10), lineno + 10)
