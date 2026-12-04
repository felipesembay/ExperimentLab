"""Structured logging with a deliberately small, non-sensitive event schema."""

import logging
import sys
from typing import Any

import structlog
from structlog.types import EventDict

_SAFE_FIELDS = frozenset(
    {
        "event",
        "level",
        "timestamp",
        "request_id",
        "method",
        "route",
        "status",
        "duration_ms",
        "job_id",
        "attempt",
        "error_code",
    }
)


def safe_fields(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Drop arbitrary values (bodies, tokens, emails, exception messages) before rendering."""
    return {key: value for key, value in event_dict.items() if key in _SAFE_FIELDS}


def configure_logging(level: str) -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            safe_fields,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelNamesMapping()[level]),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=False,
    )
