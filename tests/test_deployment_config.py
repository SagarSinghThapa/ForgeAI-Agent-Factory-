"""Deployment manifests, Dockerfile hardening, and runtime config tests."""

from pathlib import Path
import yaml

from forge.core.config import Settings

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_deployment_files_present_and_hardened():
    """Verify Dockerfiles use non-root users, runtime proxy config, durable paths, and zero embedded secrets."""
    backend_df = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    frontend_df = (REPO_ROOT / "web" / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
    next_cfg = (REPO_ROOT / "web" / "next.config.ts").read_text(encoding="utf-8")
    proxy_route = (REPO_ROOT / "web" / "src" / "app" / "api" / "[...path]" / "route.ts").read_text(encoding="utf-8")
    env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")

    assert "USER forgeai" in backend_df
    assert "HEALTHCHECK" in backend_df
    assert "RUNS_DIR=/app/data/runs" in backend_df
    assert "DRAFTS_DIR=/app/data/drafts" in backend_df
    assert "nvapi-" not in backend_df

    assert "USER nextjs" in frontend_df
    assert ".next/standalone" in frontend_df
    assert "ENV NODE_ENV=production" in frontend_df
    assert "BACKEND_INTERNAL_URL=" in frontend_df
    # Runtime proxy should NOT freeze BACKEND_INTERNAL_URL as a build ARG
    assert "ARG BACKEND_INTERNAL_URL" not in frontend_df

    assert ".env" in dockerignore
    assert 'output: "standalone"' in next_cfg
    assert "async rewrites(" not in next_cfg

    assert 'dynamic = "force-dynamic"' in proxy_route
    assert "BACKEND_INTERNAL_URL" in proxy_route

    for required_var in [
        "NVIDIA_API_KEY",
        "FORGE_API_TOKEN",
        "FORGE_REQUIRE_AUTH",
        "CORS_ORIGINS",
        "DATABASE_URL",
        "RUNS_DIR",
        "DRAFTS_DIR",
        "MAX_CONCURRENT_RUNS",
        "RATE_LIMIT_REQUESTS_PER_MIN",
        "BACKEND_INTERNAL_URL",
    ]:
        assert required_var in env_example


def test_docker_compose_and_render_yaml_valid():
    """Verify docker-compose.yml and render.yaml place DB, runs, and drafts under /app/data."""
    compose = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    assert "backend" in services and "frontend" in services
    assert "forgeai_data:/app/data" in services["backend"]["volumes"]
    assert services["backend"]["environment"]["DATABASE_URL"] == "sqlite:////app/data/forge.db"
    assert services["backend"]["environment"]["RUNS_DIR"] == "/app/data/runs"
    assert services["backend"]["environment"]["DRAFTS_DIR"] == "/app/data/drafts"
    assert "forgeai_data" in compose["volumes"]
    assert "http://backend:8000" == services["frontend"]["environment"]["BACKEND_INTERNAL_URL"]

    render = yaml.safe_load((REPO_ROOT / "render.yaml").read_text(encoding="utf-8"))
    by_name = {s["name"]: s for s in render["services"]}
    assert "forgeai-backend" in by_name and "forgeai-frontend" in by_name

    backend_env = {e["key"]: e for e in by_name["forgeai-backend"]["envVars"]}
    assert by_name["forgeai-backend"]["disk"]["mountPath"] == "/app/data"
    assert backend_env["DATABASE_URL"]["value"] == "sqlite:////app/data/forge.db"
    assert backend_env["RUNS_DIR"]["value"] == "/app/data/runs"
    assert backend_env["DRAFTS_DIR"]["value"] == "/app/data/drafts"

    frontend_env = {e["key"]: e for e in by_name["forgeai-frontend"]["envVars"]}
    assert "BACKEND_INTERNAL_URL" in frontend_env
    assert frontend_env["NEXT_PUBLIC_API_URL"]["value"] == "/api"


def test_runtime_storage_path_resolution(tmp_path: Path):
    """Verify Settings resolves default workspace paths locally and explicit persistent volume overrides in prod."""
    default_settings = Settings(workspace_root=tmp_path)
    assert default_settings.resolve_runs_dir() == (tmp_path / "artifacts" / "runs").resolve()
    assert default_settings.resolve_drafts_dir() == (tmp_path / "artifacts" / "drafts").resolve()

    mounted_runs = tmp_path / "mounted_data" / "runs"
    mounted_drafts = tmp_path / "mounted_data" / "drafts"
    override_settings = Settings(
        workspace_root=tmp_path,
        runs_dir=mounted_runs,
        drafts_dir=mounted_drafts,
    )
    assert override_settings.resolve_runs_dir() == mounted_runs
    assert override_settings.resolve_drafts_dir() == mounted_drafts
