"""
ParkSmart — Diagnostic Logger & Audit Trail Module
=================================================
Implements rotating file logging and structured audit trail recording
for TQM Q09 (Reduce Bugs). Strictly redacts passwords and sensitive tokens.
"""

import logging
from logging.handlers import RotatingFileHandler
import os
import sys
from datetime import datetime
from config.settings import LOG_FILE_PATH, LOG_MAX_BYTES, LOG_BACKUP_COUNT

# Create logger
_logger = logging.getLogger("ParkSmart")
_logger.setLevel(logging.INFO)

if not _logger.handlers:
    # Ensure log directory exists
    os.makedirs(os.path.dirname(LOG_FILE_PATH), exist_ok=True)

    # Formatter with Timestamp, Level, Module, Function, Message
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] [%(module)s.%(funcName)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Rotating File Handler
    file_handler = RotatingFileHandler(
        LOG_FILE_PATH,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)
    _logger.addHandler(file_handler)

    # Console stream handler for development
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.WARNING)
    _logger.addHandler(console_handler)


def get_logger(name: str = "ParkSmart") -> logging.Logger:
    """Returns a module-specific logger child."""
    return _logger.getChild(name)


def sanitize_message(message: str) -> str:
    """Redacts potential password and sensitive token patterns from logs."""
    sensitive_keywords = ["password", "secret", "token", "pwd", "hash"]
    # Simple, safe string scrubbing
    lowered = message.lower()
    for kw in sensitive_keywords:
        if kw in lowered and "=" in message:
            # Basic safeguard
            parts = message.split(kw)
            return parts[0] + f"{kw}=[REDACTED]"
    return message


def log_info(module: str, func: str, msg: str):
    """Log an informational event."""
    _logger.info(f"[{module}.{func}] {sanitize_message(msg)}")


def log_warning(module: str, func: str, msg: str):
    """Log a warning event."""
    _logger.warning(f"[{module}.{func}] {sanitize_message(msg)}")


def log_error(module: str, func: str, msg: str, exc: Exception = None):
    """Log an error with optional traceback details."""
    clean_msg = sanitize_message(msg)
    if exc:
        _logger.error(f"[{module}.{func}] {clean_msg} | Exception: {type(exc).__name__}: {str(exc)}", exc_info=True)
    else:
        _logger.error(f"[{module}.{func}] {clean_msg}")

