"""Split a raw log blob into individual error chunks."""

from __future__ import annotations

import re

# A new block begins at a loguru/stdlib timestamped ERROR/CRITICAL line OR a bare Traceback line
# The key insight: if a loguru header is immediately followed by a Traceback, they belong together.
_BLOCK_START_RE = re.compile(
    r"^(?:"
    r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}[^\n]*(?:ERROR|CRITICAL)"  # loguru/stdlib timestamped
    r"|"
    r"Traceback \(most recent call last\)"                               # bare Python traceback
    r")",
    re.MULTILINE,
)

_LOGURU_LINE_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}[^\n]*(?:ERROR|CRITICAL)"
)


def split_logs(raw_log: str) -> list[str]:
    """
    Split a raw log string into individual error blocks.

    Loguru format: each error block is a timestamped header line followed
    optionally by a Traceback section. They are merged into one chunk.
    """
    starts = [m.start() for m in _BLOCK_START_RE.finditer(raw_log)]

    if not starts:
        stripped = raw_log.strip()
        return [stripped] if stripped else []

    # Collect raw slices
    raw_chunks: list[str] = []
    for i, pos in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(raw_log)
        chunk = raw_log[pos:end].strip()
        if chunk:
            raw_chunks.append(chunk)

    # Merge: if a chunk is a bare "Traceback..." that immediately follows
    # a loguru header chunk, combine them.
    merged: list[str] = []
    i = 0
    while i < len(raw_chunks):
        chunk = raw_chunks[i]
        if (
            i + 1 < len(raw_chunks)
            and _LOGURU_LINE_RE.match(chunk)
            and raw_chunks[i + 1].startswith("Traceback")
        ):
            merged.append(chunk + "\n" + raw_chunks[i + 1])
            i += 2
        else:
            merged.append(chunk)
            i += 1

    return merged


if __name__ == "__main__":
    raw_log = """
2026-04-17 11:35:19 | DEBUG | __main__:<module>:32 - Debug info
2026-04-17 11:35:19 | INFO | __main__:<module>:33 - Process started
2026-04-17 11:35:19 | WARNING | __main__:<module>:34 - Something looks odd
2026-04-17 11:35:19 | ERROR | __main__:<module>:35 - This is an error
2026-04-17 11:35:19 | ERROR | __main__:<module>:40 - Something crashed
Traceback (most recent call last):

> File "D:\Projects\_temp_\loguru\test.py", line 38, in <module>
    x = 1 / 0

ZeroDivisionError: division by zero0
"""
    print(split_logs(raw_log))
    
