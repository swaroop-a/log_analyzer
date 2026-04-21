"""
Persistent cache + memory for error signatures and fixes.

Schema per entry:
{
  "signature": str,
  "error_type": str,
  "file": str,
  "fix": str,
  "patch": str,
  "timestamp": str,
  "applied": bool
}
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import CACHE_DIR
from utils.logger import get_logger

logger = get_logger("cache_manager")

_CACHE_FILE = Path(CACHE_DIR) / "fix_cache.json"


def _load_cache() -> dict[str, dict]:
    if _CACHE_FILE.exists():
        try:
            return json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _save_cache(data: dict[str, dict]) -> None:
    _CACHE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def generate_error_signature(error_type: str, message: str, code_snippet: str) -> str:
    """
    Produce a stable SHA-256 signature for an (error, code) pair.
    Used as the cache key.
    """
    raw = f"{error_type}||{message[:200]}||{code_snippet[:500]}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def get_cached_fix(signature: str) -> Optional[dict]:
    """Return cached entry if it exists, else None."""
    cache = _load_cache()
    entry = cache.get(signature)
    if entry:
        logger.info(f"Cache HIT for signature={signature}")
    return entry


def store_fix(
    signature: str,
    error_type: str,
    file: str,
    fix: str,
    patch: str,
) -> None:
    """Persist a new fix to the cache."""
    cache = _load_cache()
    cache[signature] = {
        "signature": signature,
        "error_type": error_type,
        "file": file,
        "fix": fix,
        "patch": patch,
        "timestamp": datetime.utcnow().isoformat(),
        "applied": False,
    }
    _save_cache(cache)
    logger.info(f"Cached fix for signature={signature}")


def mark_applied(signature: str) -> None:
    """Mark a cached fix as applied."""
    cache = _load_cache()
    if signature in cache:
        cache[signature]["applied"] = True
        _save_cache(cache)


def is_fix_applied(file_content: str, fix: str) -> bool:
    """
    Heuristic check: does the file already contain the suggested fix?
    Looks for key non-trivial lines from the fix in the file.
    """
    if not fix:
        return False
    fix_lines = [l.strip() for l in fix.splitlines() if l.strip() and not l.startswith("#")]
    if not fix_lines:
        return False
    # Consider applied if >50% of fix lines are present in file
    present = sum(1 for fl in fix_lines if fl in file_content)
    ratio = present / len(fix_lines)
    result = ratio >= 0.5
    logger.info(f"is_fix_applied ratio={ratio:.2f} → {result}")
    return result
