"""FastAPI route handlers for factory runs management and live execution."""

import uuid
from typing import List, Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from forge.api.manager import execution_manager, validate_upload_filename
from forge.api.models import RunStatusResponse, RunSummaryResponse
from forge.core.errors import ConcurrencyError, SecurityViolationError
from forge.core.llm.base import LLMProviderError, ProviderConnectionError
from forge.core.logging import scrub_secrets
from forge.ingestion.pipeline import SUPPORTED_CORPUS_EXTENSIONS

router = APIRouter()

ALLOWED_EXTENSIONS = set(SUPPORTED_CORPUS_EXTENSIONS)
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB


@router.get("/runs", response_model=List[RunSummaryResponse])
async def list_runs() -> List[RunSummaryResponse]:
    """List all completed demonstration packages and user-launched factory runs."""
    return execution_manager.list_all_runs()


@router.post("/runs", response_model=RunStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_run(
    brief: str = Form(..., description="One-paragraph requirements brief for the agent"),
    run_id: Optional[str] = Form(None, description="Optional custom run identifier"),
    model_provider: str = Form("nemotron", description="LLM provider"),
    model_name: str = Form("nvidia/nemotron-3.5-lightning-30b-a3b", description="Model identifier"),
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

    # Validate file types, paths, duplicates, and read contents
    validated_documents = []
    seen_filenames = set()
    for file in files:
        if not file.filename:
            continue
        try:
            safe_name = validate_upload_filename(file.filename)
        except SecurityViolationError as sec_err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(sec_err),
            )

        folded = safe_name.lower()
        if folded in seen_filenames:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate filename '{safe_name}' in upload batch. Each document must have a unique filename.",
            )
        seen_filenames.add(folded)

        ext = "." + safe_name.split(".")[-1].lower() if "." in safe_name else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{safe_name}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            )
        content = await file.read()
        if len(content) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File '{safe_name}' exceeds maximum allowed size of 25MB.",
            )
        validated_documents.append((safe_name, content))

    if not validated_documents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid files provided.",
        )

    # Enforce safe parameter ranges
    max_iters = min(max(1, max_iterations), 3)
    min_cases = min(max(5, min_eval_cases), 100)

    # Start managed background execution
    try:
        status_resp = await execution_manager.start_run(
            run_id=assigned_run_id,
            brief=brief.strip(),
            documents=validated_documents,
            model_provider=model_provider,
            model_name=model_name,
            max_iterations=max_iters,
            min_eval_cases=min_cases,
        )
    except (SecurityViolationError, ValueError) as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=scrub_secrets(str(val_err)),
        )
    except (ConcurrencyError, FileExistsError) as conf_err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=scrub_secrets(str(conf_err)),
        )
    except (ProviderConnectionError, LLMProviderError) as prov_err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=scrub_secrets(str(prov_err)),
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
    try:
        return await execution_manager.resume_run(run_id)
    except FileNotFoundError as fnf_err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(fnf_err),
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except ConcurrencyError as conf_err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=scrub_secrets(str(conf_err)),
        )
    except (ProviderConnectionError, LLMProviderError) as prov_err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=scrub_secrets(str(prov_err)),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to resume run: {scrub_secrets(str(e))}",
        )
