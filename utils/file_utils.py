"""File utility helpers."""

from pathlib import Path


def read_file(path: str) -> str:
    """Read and return the full content of a file."""
    return Path(path).read_text(encoding="utf-8")


def file_exists(path: str) -> bool:
    return Path(path).exists()


def count_tokens(text: str) -> int:
    """Rough token estimate: ~4 chars per token."""
    return max(1, len(text) // 4)
