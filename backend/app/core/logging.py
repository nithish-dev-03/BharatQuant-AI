import json
import logging
import re
import sys
from datetime import UTC, datetime

_SECRET_PATTERNS = [
    re.compile(
        r"(authkey|authorization|password|token|secret)['\"]?\s*[:=]\s*['\"]?([^\s,'\"&]+)", re.I
    ),
    re.compile(r"\b(\+?91)?([6-9]\d{9})\b"),
]


def redact_sensitive_text(text: str) -> str:
    """Redact API keys, passwords, and Indian mobile numbers from log output."""
    masked = _SECRET_PATTERNS[0].sub(lambda m: f"{m.group(1)}=***REDACTED***", text)
    masked = _SECRET_PATTERNS[1].sub(lambda m: f"{m.group(1) or ''}******{m.group(2)[-4:]}", masked)
    return masked


class RedactingJsonFormatter(logging.Formatter):
    """Structured JSON log formatter with secret redaction."""

    def format(self, record: logging.LogRecord) -> str:
        message = redact_sensitive_text(record.getMessage())
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": message,
        }
        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))
        return json.dumps(payload)


def configure_logging(level: str = "INFO") -> None:
    """Configure root structured logging."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(RedactingJsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
