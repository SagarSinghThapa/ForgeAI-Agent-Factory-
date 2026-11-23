from pathlib import Path
from typing import Union
from forge.core.errors import SecurityViolationError


def resolve_safe_path(target_path: Union[str, Path], allowed_root: Union[str, Path]) -> Path:
    """
    Resolves a target path and guarantees it resides strictly within the allowed root directory.
    Prevents path traversal attacks (e.g. '../', drive hopping, symlink escapes).
    """
    try:
        resolved_root = Path(allowed_root).resolve(strict=False)
        resolved_target = (resolved_root / Path(target_path)).resolve(strict=False)
    except Exception as e:
        raise SecurityViolationError(f"Failed to resolve path: {e}")

    try:
        # Check if resolved_target is relative to resolved_root
        resolved_target.relative_to(resolved_root)
    except ValueError:
        raise SecurityViolationError(
            f"Access denied: Path '{target_path}' resolves outside allowed workspace root '{allowed_root}'."
        )

    return resolved_target
