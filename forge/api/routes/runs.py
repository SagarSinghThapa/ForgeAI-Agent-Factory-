"""FastAPI route handlers for factory runs management and live execution."""

import uuid
from typing import List, Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from forge.api.manager import execution_manager
from forge.api.models import RunStatusResponse, RunSummaryResponse

router = APIRouter()

ALLOWED_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".pdf", ".docx", ".log", ".yaml", ".yml"}
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB


@router.get("/runs", response_model=List[RunSummaryResponse])
async def list_runs() -> List[RunSummaryResponse]:
    """List all completed demonstration packages and user-launched factory runs."""
    return execution_manager.list_all_runs()


@router.post("/runs", response_model=RunStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_run(
    brief: str = Form(..., description="One-paragraph requirements brief for the agent"),
    run_id: Optional[str] = Form(None, description="Optional custom run identifier"),
    model_provider: str = Form("ollama", description="LLM provider"),
    model_name: str = Form("llama3.2:3b", description="Model identifier"),
    max_iterations: int = Form(3, description="Maximum optimization iterations (<=3)"),
    min_eval_cases: int = Form(20, description="Minimum evaluation test cases (>=20)"),
    files: List[UploadFile] = File(..., description="Corpus documents to ingest"),
) -> RunStatusResponse:
    """Launch a new unattended factory run with uploaded corpus documents."""
    if not brief or len(brief.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Brief must be a descriptive string of at least 10 characters.",
        )

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one document must be uploaded.",
        )

    # Sanitize run_id
    assigned_run_id = run_id.strip() if run_id and run_id.strip() else f"run_{uuid.uuid4().hex[:8]}"
    assigned_run_id = execution_manager.sanitize_run_id(assigned_run_id)

    # Validate file types and read contents
    validated_documents = []
    for file in files:
        if not file.filename:
            continue
        ext = "." + file.filename.split(".")[-1].lower() if "." in file.filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{file.filename}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            )
        content = await file.read()
        if len(content) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File '{file.filename}' exceeds maximum allowed size of 25MB.",
            )
        validated_documents.append((file.filename, content))

    if not validated_documents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid files provided.",
        )

    # Enforce safe parameter ranges
    max_iters = min(max(1, max_iterations), 3)
    min_cases = min(max(5, min_eval_cases), 100)

    # Start managed background execution
    status_resp = await execution_manager.start_run(
        run_id=assigned_run_id,
        brief=brief.strip(),
        documents=validated_documents,
        model_provider=model_provider,
        model_name=model_name,
        max_iterations=max_iters,
        min_eval_cases=min_cases,
    )

    return status_resp


@router.get("/runs/{run_id}", response_model=RunStatusResponse)
async def get_run_status(run_id: str) -> RunStatusResponse:
    """Get the live execution progress or completed status of a specific run."""
    status_resp = execution_manager.get_run_status(run_id)
    if not status_resp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{run_id}' not found.",
        )
    return status_resp


@router.post("/runs/{run_id}/resume", response_model=RunStatusResponse)
async def resume_run(run_id: str) -> RunStatusResponse:
    """Resume an interrupted factory run from its latest persisted checkpoint."""
    run_dir = execution_manager.locate_run_dir(run_id)
    if not run_dir:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{run_id}' not found.",
        )

    chk_dir = run_dir / "checkpoints"
    if not chk_dir.exists() or not list(chk_dir.glob("stage_*.json")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No checkpoints found to resume run '{run_id}'.",
        )

    # Trigger recovery via AgentFactoryOrchestrator
    try:
        from forge.factory.models import FactoryConfig
        from forge.factory.orchestrator import AgentFactoryOrchestrator

        brief = ""
        brief_file = run_dir / "BRIEF.md"
        if brief_file.exists():
            with open(brief_file, "r", encoding="utf-8") as f:
                brief = f.read()

        config = FactoryConfig(
            brief=brief,
            documents_dir=run_dir / "documents",
            output_dir=run_dir,
            unattended=True,
        )
        orchestrator = AgentFactoryOrchestrator(config=config, run_id=run_id)

        # Run resume in background thread
        import asyncio
        asyncio.create_task(asyncio.to_thread(orchestrator.resume))

        return RunStatusResponse(
            run_id=run_id,
            status="running",
            current_stage="RESUMING",
            stage_index=1,
            total_stages=9,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to resume run: {e}",
        )
