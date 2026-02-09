"""Logging setup for the Podium application.

Named log_config.py to avoid shadowing the stdlib logging module.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

_initialized = False

LOG_DIR = os.path.join(os.path.expanduser("~"), ".cache", "podium")
LOG_FILE = os.path.join(LOG_DIR, "podium.log")
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
BACKUP_COUNT = 4


def setup_logging(debug: bool = False, quiet: bool = False) -> None:
    """Initialize logging with file rotation. Idempotent.

    Priority: quiet (ERROR) > debug (DEBUG) > default (INFO).
    """
    global _initialized
    if _initialized:
        return
    _initialized = True

    os.makedirs(LOG_DIR, exist_ok=True)

    root_logger = logging.getLogger("podium")
    if quiet:
        root_logger.setLevel(logging.ERROR)
    elif debug:
        root_logger.setLevel(logging.DEBUG)
    else:
        root_logger.setLevel(logging.INFO)

    # Avoid duplicate handlers if called multiple times
    if not root_logger.handlers:
        formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

        file_handler = RotatingFileHandler(LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT)
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.DEBUG)
        root_logger.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Return a logger under the podium namespace."""
    return logging.getLogger(f"podium.{name}")
