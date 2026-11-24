import os
import sys
import asyncio
from pathlib import Path

# Ensure project root is always in sys.path
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# On Windows, use ProactorEventLoop (standard default in Python 3.8+) for IOCP and async HTTP/subprocess support
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import pytest


@pytest.fixture
def temp_workspace(tmp_path: Path):
    """Provides an isolated temporary workspace directory."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    return workspace


@pytest.fixture
def mock_env():
    """Provides a controlled mock environment fixture."""
    original_env = os.environ.copy()
    yield
    os.environ.clear()
    os.environ.update(original_env)
