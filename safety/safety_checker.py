"""Safety layer — rejects fixes that introduce security risks."""

from __future__ import annotations

import re
from config import SAFETY_REJECT_PATTERNS
from utils.logger import get_logger

logger = get_logger("safety_checker")

# Additional dangerous patterns (regex)
_DANGEROUS_REGEX = [
    re.compile(r"eval\s*\("),
    re.compile(r"exec\s*\("),
    re.compile(r"__import__\s*\("),
    re.compile(r"os\.system\s*\("),
    re.compile(r"subprocess\.(call|run|Popen)\s*\("),
    re.compile(r"open\s*\(.+['\"]w['\"]"),  # arbitrary file writes
    re.compile(r"chmod\s*\("),
    re.compile(r"shutil\.rmtree"),
]


def is_safe(fix_text: str) -> tuple[bool, str]:
    """
    Check whether a proposed fix is safe to apply.

    Returns:
        (True, "") if safe
        (False, reason) if unsafe
    """
    lower = fix_text.lower()

    for pattern in SAFETY_REJECT_PATTERNS:
        if pattern.lower() in lower:
            reason = f"Fix contains rejected keyword: {pattern!r}"
            logger.info(f"SAFETY REJECT: {reason}")
            return False, reason

    for regex in _DANGEROUS_REGEX:
        if regex.search(fix_text):
            reason = f"Fix contains dangerous pattern: {regex.pattern!r}"
            logger.info(f"SAFETY REJECT: {reason}")
            return False, reason

    return True, ""
