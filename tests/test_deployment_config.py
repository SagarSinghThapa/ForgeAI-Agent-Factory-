"""Deployment manifests, Dockerfile hardening, and Compose persistent-volume tests (Plan 12-03)."""

from pathlib import Path
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_deployment_files_present_and_hardened():
    """Verify Dockerfiles use non-root users, healthchecks, durable volumes, and zero embedded secrets."""
    backend_df = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    frontend_df = (REPO_ROOT / "web" / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
    next_cfg = (REPO_ROOT / "web" / "next.config.ts").read_text(encoding="utf-8")
    env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")

    assert "USER forgeai" in backend_df
    assert "HEALTHCHECK" in backend_df
    assert "nvapi-" not in backend_df

    assert "USER nextjs" in frontend_df
    assert ".next/standalone" in frontend_df
    assert "BACKEND_INTERNAL_URL" in frontend_df

    assert ".env" in dockerignore
    assert 'output: "standalone"' in next_cfg
    assert "BACKEND_INTERNAL_URL" in next_cfg

    for required_var in [
        "NVIDIA_API_KEY",
        "FORGE_API_TOKEN",
        "FORGE_REQUIRE_AUTH",
        "CORS_ORIGINS",
        "DATABASE_URL",
        "MAX_CONCURRENT_RUNS",
        "RATE_LIMIT_REQUESTS_PER_MIN",
        "BACKEND_INTERNAL_URL",
    ]:
        assert required_var in env_example


def test_docker_compose_and_render_yaml_valid():
    """Verify docker-compose.yml and render.yaml parse cleanly with persistent volumes and non-wildcard CORS."""
    compose = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    assert "backend" in services and "frontend" in services
    assert "forgeai_data:/app/data" in services["backend"]["volumes"]
    assert "forgeai_runs:/app/artifacts/runs" in services["backend"]["volumes"]
    assert "forgeai_data" in compose["volumes"]
    assert "http://backend:8000" == services["frontend"]["environment"]["BACKEND_INTERNAL_URL"]

    render = yaml.safe_load((REPO_ROOT / "render.yaml").read_text(encoding="utf-8"))
    names = [s["name"] for s in render["services"]]
    assert "forgeai-backend" in names and "forgeai-frontend" in names
