import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# Secret scrubbing patterns
SECRET_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9_\-\.]{8,}", re.IGNORECASE),
    re.compile(r"(X-Forge-Token['\"]?\s*[:=\s]\s*['\"]?)[A-Za-z0-9_\-\.]{6,}(['\"]?)", re.IGNORECASE),
    re.compile(r"((?:api[_-]?key|secret|token|password|auth|key)['\"]?\s*[:=\s]\s*['\"]?)[A-Za-z0-9_\-\.]{8,}(['\"]?)", re.IGNORECASE),
    re.compile(r"(nvapi-)[A-Za-z0-9_\-]{10,}", re.IGNORECASE),
]


def scrub_secrets(text: str) -> str:
    """Mask sensitive tokens, API keys, and credentials."""
    if not isinstance(text, str):
        return text
    scrubbed = text
    for pattern in SECRET_PATTERNS:
        scrubbed = pattern.sub(r"\1***REDACTED***", scrubbed)
    return scrubbed


class StructuredLogger:
    """JSON structured logger with secret scrubbing and metadata enrichment."""
    def __init__(self, name: str):
        self.name = name
        self._logger = logging.getLogger(name)
        if not self._logger.handlers:
            handler = logging.StreamHandler(sys.stdout)
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._logger.addHandler(handler)
            self._logger.setLevel(logging.INFO)

    def _log(self, level: str, message: str, context: Optional[Dict[str, Any]] = None, **kwargs):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "logger": self.name,
            "level": level,
            "message": scrub_secrets(message),
            "context": context or {},
            **kwargs,
        }
        sanitized_json = scrub_secrets(json.dumps(payload))
        getattr(self._logger, level.lower(), self._logger.info)(sanitized_json)

    def info(self, message: str, context: Optional[Dict[str, Any]] = None, **kwargs):
        self._log("INFO", message, context=context, **kwargs)

    def warn(self, message: str, context: Optional[Dict[str, Any]] = None, **kwargs):
        self._log("WARNING", message, context=context, **kwargs)

    def warning(self, message: str, context: Optional[Dict[str, Any]] = None, **kwargs):
        self._log("WARNING", message, context=context, **kwargs)

    def error(self, message: str, context: Optional[Dict[str, Any]] = None, **kwargs):
        self._log("ERROR", message, context=context, **kwargs)

    def debug(self, message: str, context: Optional[Dict[str, Any]] = None, **kwargs):
        self._log("DEBUG", message, context=context, **kwargs)


def get_logger(name: str) -> StructuredLogger:
    """Factory function returning a StructuredLogger instance."""
    return StructuredLogger(name)
