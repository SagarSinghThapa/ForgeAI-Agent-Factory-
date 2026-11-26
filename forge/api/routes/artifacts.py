"""FastAPI route handlers for retrieving verified run artifacts."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status

from forge.api.manager import execution_manager
from forge.api.models import (
    KnowledgeBaseResponse,
    KnowledgeChunkItem,
    KnowledgeDocumentItem,
)
from forge.api.security import verify_run_read_auth

router = APIRouter()


def _get_run_dir_or_404(run_id: str, request: Optional[Request] = None) -> Path:
    """Enforce private run auth before locating directory or raising 404."""
    if request is not None:
        verify_run_read_auth(run_id, request)
    run_dir = execution_manager.locate_run_dir(run_id)
    if not run_dir:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{run_id}' not found.",
        )
    return run_dir


@router.get("/runs/{run_id}/manifest")
async def get_run_manifest(run_id: str, _: None = Depends(verify_run_read_auth)) -> Dict[str, Any]:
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
async def get_run_groundability(run_id: str, _: None = Depends(verify_run_read_auth)) -> Dict[str, Any]:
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
async def get_agent_definition(run_id: str, _: None = Depends(verify_run_read_auth)) -> Dict[str, Any]:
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
async def get_run_evaluation(run_id: str, _: None = Depends(verify_run_read_auth)) -> Dict[str, Any]:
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
async def get_run_report(run_id: str, _: None = Depends(verify_run_read_auth)) -> Dict[str, Any]:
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
async def list_run_artifacts(run_id: str, _: None = Depends(verify_run_read_auth)) -> List[Dict[str, Any]]:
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


@router.get("/runs/{run_id}/knowledge", response_model=KnowledgeBaseResponse)
async def get_run_knowledge(run_id: str, _: None = Depends(verify_run_read_auth)) -> KnowledgeBaseResponse:
    """Retrieve indexed corpus documents and chunks from ingestion_manifest.json."""
    run_dir = _get_run_dir_or_404(run_id)
    ing_path = run_dir / "ingestion_manifest.json"
    if not ing_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge Base index not yet generated for run '{run_id}'.",
        )

    with open(ing_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    raw_chunks = data.get("chunks", [])
    chunk_items: List[KnowledgeChunkItem] = []
    chunks_per_doc: Dict[str, int] = {}
    for c in raw_chunks:
        meta = c.get("metadata", {}) or {}
        doc_id = str(meta.get("doc_id", ""))
        chunks_per_doc[doc_id] = chunks_per_doc.get(doc_id, 0) + 1
        content = str(c.get("content", ""))
        chunk_items.append(
            KnowledgeChunkItem(
                chunk_id=str(c.get("chunk_id", "")),
                doc_id=doc_id,
                filename=str(meta.get("source_filename", "")),
                doc_type=str(meta.get("doc_type", "")),
                chunk_index=int(meta.get("chunk_index", 0) or 0),
                total_chunks=int(meta.get("total_chunks", 1) or 1),
                page_number=meta.get("page_number"),
                row_number=meta.get("row_number"),
                char_count=int(meta.get("char_count", len(content)) or len(content)),
                content=content,
            )
        )

    raw_docs = data.get("documents", [])
    doc_items: List[KnowledgeDocumentItem] = []
    for d in raw_docs:
        doc_id = str(d.get("doc_id", ""))
        raw_text = str(d.get("raw_text", ""))
        d_meta = d.get("metadata", {}) or {}
        doc_items.append(
            KnowledgeDocumentItem(
                doc_id=doc_id,
                filename=str(d.get("filename", "")),
                doc_type=str(d.get("doc_type", "")),
                char_count=int(d_meta.get("char_count", len(raw_text)) or len(raw_text)),
                page_count=d.get("page_count"),
                row_count=d.get("row_count"),
                chunks_count=chunks_per_doc.get(doc_id, 0),
                excerpt=raw_text[:280].strip(),
            )
        )

    return KnowledgeBaseResponse(
        run_id=run_id,
        total_docs=len(doc_items),
        total_chunks=len(chunk_items),
        documents=doc_items,
        chunks=chunk_items,
    )


@router.get("/runs/{run_id}/optimization")
async def get_run_optimization(run_id: str, _: None = Depends(verify_run_read_auth)) -> Dict[str, Any]:
    """Retrieve closed-loop critic-optimizer scorecards, patches, and unified diffs."""
    run_dir = _get_run_dir_or_404(run_id)
    opt_path = run_dir / "optimization_history.json"
    if not opt_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Optimization history not yet generated for run '{run_id}'.",
        )
    with open(opt_path, "r", encoding="utf-8") as f:
        return json.load(f)
