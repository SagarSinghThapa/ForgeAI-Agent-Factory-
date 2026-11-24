"""FastAPI route handlers for retrieving verified run artifacts."""

import json
from pathlib import Path
from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException, status

from forge.api.manager import execution_manager

router = APIRouter()


def _get_run_dir_or_404(run_id: str) -> Path:
    """Helper to locate the run directory or raise 404."""
    run_dir = execution_manager.locate_run_dir(run_id)
    if not run_dir:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{run_id}' not found.",
        )
    return run_dir


@router.get("/runs/{run_id}/manifest")
async def get_run_manifest(run_id: str) -> Dict[str, Any]:
    """Retrieve the cryptographic run manifest and SHA-256 artifact hashes."""
    run_dir = _get_run_dir_or_404(run_id)
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Manifest not found for run '{run_id}'. Run may still be in progress.",
        )
    with open(manifest_path, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("/runs/{run_id}/groundability")
async def get_run_groundability(run_id: str) -> Dict[str, Any]:
    """Retrieve the groundability report and supported/unsupported topic analysis."""
    run_dir = _get_run_dir_or_404(run_id)
    ground_path = run_dir / "groundability_report.json"
    if not ground_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Groundability report not yet generated for run '{run_id}'.",
        )
    with open(ground_path, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("/runs/{run_id}/agent")
async def get_agent_definition(run_id: str) -> Dict[str, Any]:
    """Retrieve the synthesized agent definition, system prompt, and tool configuration."""
    run_dir = _get_run_dir_or_404(run_id)
    agent_final = run_dir / "agent_definition_final.json"
    agent_init = run_dir / "agent_definition_initial.json"
    agent_runnable = run_dir / "runnable_agent" / "agent_definition.json"

    chosen_path = None
    if agent_final.exists():
        chosen_path = agent_final
    elif agent_runnable.exists():
        chosen_path = agent_runnable
    elif agent_init.exists():
        chosen_path = agent_init

    if not chosen_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent definition not yet generated for run '{run_id}'.",
        )

    with open(chosen_path, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("/runs/{run_id}/evaluation")
async def get_run_evaluation(run_id: str) -> Dict[str, Any]:
    """Retrieve development and held-out evaluation datasets, traces, and verdicts."""
    run_dir = _get_run_dir_or_404(run_id)
    dev_path = run_dir / "dev_evaluation_result.json"
    ho_path = run_dir / "held_out_evaluation_result.json"
    ds_path = run_dir / "evaluation_dataset.json"

    result: Dict[str, Any] = {"run_id": run_id}

    if dev_path.exists():
        with open(dev_path, "r", encoding="utf-8") as f:
            result["dev"] = json.load(f)

    if ho_path.exists():
        with open(ho_path, "r", encoding="utf-8") as f:
            result["held_out"] = json.load(f)

    if ds_path.exists():
        with open(ds_path, "r", encoding="utf-8") as f:
            ds = json.load(f)
            result["dataset_metadata"] = ds.get("metadata", {})
            result["categories_present"] = ds.get("metadata", {}).get("categories_present", [])
            result["total_cases"] = len(ds.get("cases", [])) + len(ds.get("held_out_cases", []))

    if "dev" not in result and "held_out" not in result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evaluation results not yet generated for run '{run_id}'.",
        )

    return result


@router.get("/runs/{run_id}/report")
async def get_run_report(run_id: str) -> Dict[str, Any]:
    """Retrieve the comprehensive quality report (JSON metrics and full Markdown memo)."""
    run_dir = _get_run_dir_or_404(run_id)
    report_json_path = run_dir / "quality_report.json"
    report_md_path = run_dir / "quality_report.md"
    audit_memo_path = run_dir / "AUDIT_MEMO.md"

    response_payload: Dict[str, Any] = {"run_id": run_id}

    if report_json_path.exists():
        with open(report_json_path, "r", encoding="utf-8") as f:
            response_payload["quality_report"] = json.load(f)

    if report_md_path.exists():
        with open(report_md_path, "r", encoding="utf-8") as f:
            response_payload["markdown_report"] = f.read()

    if audit_memo_path.exists():
        with open(audit_memo_path, "r", encoding="utf-8") as f:
            response_payload["audit_memo"] = f.read()

    if "quality_report" not in response_payload and "markdown_report" not in response_payload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quality report not yet generated for run '{run_id}'.",
        )

    return response_payload


@router.get("/runs/{run_id}/artifacts")
async def list_run_artifacts(run_id: str) -> List[Dict[str, Any]]:
    """List all individual generated artifacts with relative paths, sizes, and hashes."""
    run_dir = _get_run_dir_or_404(run_id)
    manifest_path = run_dir / "manifest.json"

    if manifest_path.exists():
        with open(manifest_path, "r", encoding="utf-8") as f:
            m = json.load(f)
            return m.get("artifacts", [])

    # If in progress, list existing files
    items = []
    for p in run_dir.rglob("*"):
        if p.is_file() and not p.name.startswith("."):
            items.append({
                "relative_path": str(p.relative_to(run_dir)).replace("\\", "/"),
                "size_bytes": p.stat().st_size,
            })
    return items
