import re
from forge.core.errors import SecurityViolationError

# Heuristics for suspicious catastrophic backtracking patterns (nested quantifiers)
SUSPICIOUS_REGEX_PATTERNS = [
    re.compile(r"(\([^\)]*[\*\+\?][^\)]*\)[\*\+\?])"),  # (a+)+ or (.*)*
    re.compile(r"(\[[^\]]*[\*\+\?][^\]]*\][\*\+\?])"),
    re.compile(r"((\w|\d|\s)\+){2,}"),                  # repeated pluses
]


def is_safe_regex(pattern: str) -> bool:
    """Checks whether a regex pattern contains catastrophic backtracking vulnerabilities."""
    if not isinstance(pattern, str):
        return False
    if len(pattern) > 500:
        return False

    for sus in SUSPICIOUS_REGEX_PATTERNS:
        if sus.search(pattern):
            return False

    try:
        re.compile(pattern)
        return True
    except re.error:
        return False


def validate_regex_pattern(pattern: str) -> None:
    """Raises SecurityViolationError if the pattern fails safety heuristics."""
    if not is_safe_regex(pattern):
        raise SecurityViolationError(f"Potential ReDoS vulnerability detected in regex pattern: {pattern}")
