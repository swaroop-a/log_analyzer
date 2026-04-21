"""Error filtering by type and other criteria."""

from __future__ import annotations

from typing import Optional

from parser.log_parser import ParsedError
from utils.logger import get_logger

logger = get_logger("error_filter")


def filter_errors(
    parsed_error: ParsedError,
    allowed_types: Optional[list[str]] = None,
) -> bool:
    """
    Return True if the error should be processed.

    Args:
        parsed_error: The parsed error to check.
        allowed_types: Optional list of error type strings to allow.
                       If None, all errors are allowed.
    """
    if not allowed_types:
        return True

    matched = any(
        t.lower() in parsed_error.error_type.lower() for t in allowed_types
    )
    if not matched:
        logger.info(
            f"Filtered out error type={parsed_error.error_type!r} "
            f"(allowed={allowed_types})"
        )
    return matched
