"""Log input handler — reads logs from files or stdin."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from utils.logger import get_logger

logger = get_logger("input_handler")


@dataclass
class LogInput:
    raw_log: str
    source: Optional[str] = None
    timestamp: Optional[str] = None
    metadata: dict = field(default_factory=dict)


def load_log_file(file_path: str) -> LogInput:
    """Read an entire log file into a LogInput."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Log file not found: {file_path}")
    raw = path.read_text(encoding="utf-8")
    logger.info(f"Loaded log file: {file_path} ({len(raw)} bytes)")
    return LogInput(raw_log=raw, source=str(path))


def load_from_stdin() -> LogInput:
    """Read log content from stdin."""
    raw = sys.stdin.read()
    return LogInput(raw_log=raw, source="stdin")


if __name__ == "__main__":
    # Example usage: read from a file or stdin
    import argparse

    parser = argparse.ArgumentParser(description="Test LogInput handler")
    parser.add_argument("--file", help="Path to log file (if not provided, reads from stdin)")
    args = parser.parse_args()

    if args.file:
        log_input = load_log_file(args.file)
    else:
        print("Reading log input from stdin (Ctrl+D to end):")
        log_input = load_from_stdin()

    print(f"Log source: {log_input.source}")
    print(f"Log content:\n{log_input.raw_log}")  # Print first 200 chars