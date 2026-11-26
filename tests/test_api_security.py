"""Security, auth isolation, rate limiting, CORS, upload limit, and secret scrubbing tests (Plan 12-02)."""

import asyncio
import json
from fastapi.testclient import TestClient
import pytest

from forge.api import manager as api_manager
from forge.api import security as api_security
from forge.api.app import app
from forge.core.config import settings
from forge.core.errors import ConcurrencyError
from forge.core.llm.base import BaseLLMClient, ProviderHealthReport, ProviderStatus
from forge.core.logging import scrub_secrets


class _AuthStubLLM(BaseLLMClient):
    async def complete(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        return (
            '{"response": "Employees get 18 days annual leave.", '
            '"citations": [{"filename": "annual_leave_policy.txt", '
            '"chunk_id": "doc_annual_leave_70a934_c0000", '
            '"excerpt": "18 days of paid annual leave"}], "refusal": false}'
        )

    async def check_health(self) -> ProviderHealthReport:
        return ProviderHealthReport(
            provider_name="AuthStubLLM",
            configured_model="stub",
            status=ProviderStatus.ONLINE,
        )


def test_private_run_isolation_and_public_demo_access(tmp_path, monkeypatch):
    """Protect private runs/chats/artifacts (401) while keeping public demo_* readable anonymously."""
    runs_root = tmp_path / "runs"
    priv_dir = runs_root / "private_secret_run"
    (priv_dir / "documents").mkdir(parents=True)
    (priv_dir / "BRIEF.md").write_text("Confidential M&A brief.", encoding="utf-8")
    (priv_dir / "manifest.json").write_text(json.dumps({"status": "completed", "artifacts": []}), encoding="utf-8")

    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)
    monkeypatch.setattr(settings, "forge_api_token", "demo-tok")
    monkeypatch.setattr(settings, "forge_require_auth", True)
    api_security.rate_limiter.reset()

    client = TestClient(app)

    # 1. Public demo artifacts & health stay accessible anonymously
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/runs/demo_a_hr_policy").status_code == 200
    assert client.get("/api/runs/demo_a_hr_policy/manifest").status_code == 200
    assert client.get("/api/runs/demo_a_hr_policy/knowledge").status_code == 200

    # 2. Unauthenticated GET /api/runs filters out private runs
    anon_runs = client.get("/api/runs").json()
    anon_ids = [r["run_id"] for r in anon_runs]
    assert "demo_a_hr_policy" in anon_ids
    assert "private_secret_run" not in anon_ids

    # 3. Private run status, artifacts, and chat history fail with 401 when unauthenticated
    for ep in [
        "/api/runs/private_secret_run",
        "/api/runs/private_secret_run/manifest",
        "/api/runs/private_secret_run/knowledge",
        "/api/runs/private_secret_run/chat",
    ]:
        r = client.get(ep)
        assert r.status_code == 401

    # 4. Mutation/LLM routes require valid bearer token
    mut = client.post("/api/runs/demo_a_hr_policy/chat", json={"query": "hello?"})
    assert mut.status_code == 401

    # 5. Authenticated caller sees private run cleanly
    auth_headers = {"Authorization": "Bearer demo-tok"}
    auth_runs = client.get("/api/runs", headers=auth_headers).json()
    assert any(r["run_id"] == "private_secret_run" for r in auth_runs)
    assert client.get("/api/runs/private_secret_run/manifest", headers=auth_headers).status_code == 200


def test_fail_closed_when_auth_required_but_misconfigured(monkeypatch):
    """Verify server fails closed (503) when FORGE_REQUIRE_AUTH=true and FORGE_API_TOKEN is empty."""
    monkeypatch.setattr(settings, "forge_require_auth", True)
    monkeypatch.setattr(settings, "forge_api_token", "")
    client = TestClient(app)

    res = client.post("/api/runs/demo_a_hr_policy/chat", json={"query": "test"})
    assert res.status_code == 503
    assert "FORGE_API_TOKEN" in res.json()["detail"]


def test_rate_limit_exhaustion_and_upload_batch_limits(monkeypatch):
    """Verify per-IP rate limiting (429 Retry-After) and upload file count/batch limits (400)."""
    monkeypatch.setattr(settings, "forge_api_token", None)
    monkeypatch.setattr(settings, "forge_require_auth", False)
    monkeypatch.setattr(settings, "rate_limit_requests_per_min", 2)
    monkeypatch.setattr(settings, "max_upload_files", 2)
    monkeypatch.setattr(settings, "max_batch_upload_mb", 1)
    api_security.rate_limiter.reset()

    client = TestClient(app)

    # Batch file count limit (> 2 files -> 400)
    too_many = [("files", (f"f{i}.txt", b"hello world content", "text/plain")) for i in range(3)]
    r_count = client.post(
        "/api/runs/clarify",
        data={"brief": "Valid brief for testing max upload files limit enforcement."},
        files=too_many,
    )
    assert r_count.status_code == 400
    assert "Too many files" in r_count.json()["detail"]

    # Rate limit hit on 3rd request within 60s
    api_security.rate_limiter.reset()
    r1 = client.post(
        "/api/runs/clarify",
        data={"brief": "short"},
        files=[("files", ("a.txt", b"hello", "text/plain"))],
    )
    r2 = client.post(
        "/api/runs/clarify",
        data={"brief": "short"},
        files=[("files", ("a.txt", b"hello", "text/plain"))],
    )
    r3 = client.post(
        "/api/runs/clarify",
        data={"brief": "short"},
        files=[("files", ("a.txt", b"hello", "text/plain"))],
    )
    assert r1.status_code == 400
    assert r2.status_code == 400
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers


@pytest.mark.asyncio
async def test_max_concurrent_runs_guard(tmp_path, monkeypatch):
    """Verify MAX_CONCURRENT_RUNS blocks excessive simultaneous background builds."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)
    monkeypatch.setattr(settings, "max_concurrent_runs", 1)
    monkeypatch.setattr(api_manager, "resolve_llm_client", lambda *args, **kwargs: _AuthStubLLM())

    started = asyncio.Event()

    class SlowOrch:
        def __init__(self, config, run_id, llm_client=None):
            self.stage_telemetries = []

        async def run(self):
            started.set()
            await asyncio.sleep(5)

    monkeypatch.setattr(api_manager, "AgentFactoryOrchestrator", SlowOrch)
    mgr = api_manager.RunExecutionManager(persistence=api_manager.PersistenceStore(db_path=tmp_path / "c.db"))
    await mgr.start_run("conc_1", "Brief one for concurrency check.", [("a.txt", b"content one.")])
    await started.wait()

    with pytest.raises(ConcurrencyError):
        await mgr.start_run("conc_2", "Brief two should exceed cap.", [("b.txt", b"content two.")])

    await mgr.cancel_run("conc_1")


def test_cors_rejection_security_headers_and_secret_scrubbing():
    """Verify invalid CORS origins are not echoed, security headers exist, and secrets are masked."""
    client = TestClient(app)

    # Disallowed origin preflight
    cors_bad = client.options(
        "/api/health",
        headers={"Origin": "https://evil.untrusted.example", "Access-Control-Request-Method": "GET"},
    )
    assert cors_bad.headers.get("access-control-allow-origin") != "https://evil.untrusted.example"

    # Security response headers
    health = client.get("/api/health")
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    # Secret scrubber masks nvapi and bearer headers
    masked = scrub_secrets("Error calling Authorization: Bearer tok1234567890 with nvapi-FakeTestKey99999")
    assert "nvapi-FakeTestKey99999" not in masked
    assert "tok1234567890" not in masked
