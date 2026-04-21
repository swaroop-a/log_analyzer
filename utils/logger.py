from loguru import logger
import sys
from pathlib import Path


def get_logger(log_file: str = "logs/app.log"):
    """Return a configured Loguru logger."""

    # Prevent duplicate handlers if called multiple times
    if not logger._core.handlers:
        Path("logs").mkdir(exist_ok=True)

        logger.remove()

        log_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level:<8}</level> | "
            "<cyan>{file}:{line}</cyan> |"
            "<level>{message}</level>"
        )

        # Console
        logger.add(
            sys.stdout,
            format=log_format,
            colorize=True,
            level="INFO",
        )

        # File
        logger.add(
            log_file,
            format=log_format,
            level="INFO",
            rotation="10 MB",
            retention="7 days",
            compression="zip",
        )

    return logger