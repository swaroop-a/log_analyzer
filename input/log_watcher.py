"""Live log file watcher — tails a file and yields complete error blocks."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Generator

from config import LIVE_POLL_INTERVAL
from utils.logger import get_logger

logger = get_logger("log_watcher")

_ERROR_START_MARKERS = ("Traceback (most recent call last)", "ERROR", "CRITICAL")


class LogWatcher:
    """Tail a log file, yielding new lines as they appear."""

    def __init__(self, file_path: str) -> None:
        self.file_path = Path(file_path)
        self._pos: int = self.file_path.stat().st_size if self.file_path.exists() else 0

    def follow(self) -> Generator[str, None, None]:
        """Yield new lines appended to the file (tail -f behaviour)."""
        logger.info(f"Starting live watch on: {self.file_path}")
        while True:
            try:
                with self.file_path.open("r", encoding="utf-8") as fh:
                    fh.seek(self._pos)
                    chunk = fh.read()
                    if chunk:
                        self._pos = fh.tell()
                        for line in chunk.splitlines(keepends=True):
                            yield line
            except FileNotFoundError:
                pass
            time.sleep(LIVE_POLL_INTERVAL)


def stream_errors(watcher: LogWatcher) -> Generator[str, None, None]:
    """
    Buffer lines from the watcher and yield complete error blocks.

    An error block starts with a known marker and ends when the next
    marker appears or when the buffer has been quiet (next iteration).
    """
    buffer: list[str] = []
    in_error = False

    for line in watcher.follow():
        is_start = any(marker in line for marker in _ERROR_START_MARKERS)

        if is_start:
            # Flush previous block if any
            if in_error and buffer:
                block = "".join(buffer).strip()
                if block:
                    yield block
                buffer = []
            in_error = True

        if in_error:
            buffer.append(line)


def run_live_monitor(file_path: str) -> Generator[str, None, None]:
    """Entry point for live monitoring. Yields complete error blocks."""
    watcher = LogWatcher(file_path)
    yield from stream_errors(watcher)
