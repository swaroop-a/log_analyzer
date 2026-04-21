"""Loguru-aware log parser — extracts structured error information."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from utils.logger import get_logger

logger = get_logger("log_parser")

# Patterns
_LOGURU_HEADER = re.compile(
    r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d+)\s*\|?\s*(ERROR|CRITICAL|WARNING)\s*\|?\s*([^:]+):(\d+)"
)
_EXCEPTION_LINE = re.compile(r"^(\w[\w.]*(?:Error|Exception|Warning|Interrupt|Exit|Stop))\s*:?\s*(.*)")
_FILE_LINE = re.compile(r'File "([^"]+)", line (\d+)')


@dataclass
class ParsedError:
    error_type: str = "UnknownError"
    message: str = ""
    file: str = ""
    line: int = 0
    stack_trace: list[str] = field(default_factory=list)
    raw: str = ""
    timestamp: Optional[str] = None


def parse_log_chunk(chunk: str) -> ParsedError:
    """
    Parse a single log chunk (one error block) into a ParsedError.

    Handles both standard Python tracebacks and loguru-formatted logs.
    """
    parsed = ParsedError(raw=chunk)
    lines = chunk.splitlines()

    # --- Loguru header ---
    for line in lines:
        m = _LOGURU_HEADER.search(line)
        if m:
            parsed.timestamp = m.group(1)
            break

    # --- Extract error type + message ---
    # Priority: last explicit exception line, then loguru inline (after " - ")
    for line in reversed(lines):
        stripped = line.strip()
        m = _EXCEPTION_LINE.match(stripped)
        if m:
            parsed.error_type = m.group(1)
            parsed.message = m.group(2).strip()
            break
        # Loguru puts exception inline: "2024-... ERROR | module:fn:10 - KeyError: 'x'"
        if " - " in stripped:
            tail = stripped.split(" - ", 1)[-1].strip()
            m2 = _EXCEPTION_LINE.match(tail)
            if m2:
                parsed.error_type = m2.group(1)
                parsed.message = m2.group(2).strip()
                break

    # --- Extract file + line number from traceback ---
    file_line_matches = _FILE_LINE.findall(chunk)
    if file_line_matches:
        last_file, last_line = file_line_matches[-1]
        parsed.file = last_file
        try:
            parsed.line = int(last_line)
        except ValueError:
            pass

    # --- Stack trace ---
    in_tb = False
    for line in lines:
        if line.startswith("Traceback"):
            in_tb = True
        if in_tb:
            parsed.stack_trace.append(line)

    if not parsed.stack_trace:
        parsed.stack_trace = lines

    logger.info(f"Parsed error: '{parsed.error_type}' in {parsed.file}:{parsed.line}")
    return parsed
