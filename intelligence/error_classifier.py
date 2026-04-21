"""Rule-based error intelligence — decides if codebase access is required."""

from __future__ import annotations

from parser.log_parser import ParsedError
from utils.logger import get_logger

logger = get_logger("error_classifier")

# Error types that almost always need code context
_NEEDS_CODE_TYPES = {
    "AttributeError",
    "TypeError",
    "KeyError",
    "ValueError",
    "IndexError",
    "NameError",
    "UnboundLocalError",
    "ImportError",
    "ModuleNotFoundError",
    "RecursionError",
    "AssertionError",
    "NotImplementedError",
}

# Error types that are usually environment-level (less need for code)
_ENV_LEVEL_TYPES = {
    "MemoryError",
    "SystemExit",
    "KeyboardInterrupt",
    "OSError",
    "PermissionError",
    "FileNotFoundError",
    "TimeoutError",
}


def needs_codebase_access(error: ParsedError) -> bool:
    """
    Decide whether the analyzer should retrieve code context for this error.

    Rules (in priority order):
    1. If we have a concrete file + line → always retrieve.
    2. If error type is in the known set → retrieve.
    3. If error type is environment-level → skip.
    4. Default: retrieve (safe side).
    """
    if error.file and error.line:
        logger.info("Codebase access: YES (file+line available)")
        return True

    if error.error_type in _NEEDS_CODE_TYPES:
        logger.info(f"Codebase access: YES (type={error.error_type})")
        return True

    if error.error_type in _ENV_LEVEL_TYPES:
        logger.info(f"Codebase access: NO (env-level type={error.error_type})")
        return False

    logger.info("Codebase access: YES (default)")
    return True
