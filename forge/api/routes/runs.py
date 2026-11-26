"""FastAPI route handlers for factory runs management and live execution."""

import json
import uuid
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status

from forge.api.manager import DraftExpiredError, execution_manager, validate_upload_filename
from forge.api.models import ClarifyDraftResponse, RunStatusResponse, RunSummaryResponse
from forge.api.security import is_request_authenticated, rate_limiter, verify_mutation_auth, verify_run_read_auth
from forge.core.config import settings
from forge.core.errors import ConcurrencyError, SecurityViolationError
from forge.core.llm.base import LLMProviderError, ProviderConnectionError
from forge.core.logging import scrub_secrets
from forge.ingestion.pipeline import SUPPORTED_CORPUS_EXTENSIONS

router = APIRouter()

ALLOWED_EXTENSIONS = set(SUPPORTED_CORPUS_EXTENSIONS)
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB


async def _validate_and_read_uploads(files: Optional[List[UploadFile]]) -> List[Tuple[str, bytes]]:
    """Validate uploaded files (count, total size, traversal, duplicates, extensions, <=25MB) and read contents."""
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one document must be uploaded.",
        )

    max_files = int(settings.max_upload_files or 20)
    if len(files) > max_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Too many files uploaded ({len(files)}). Maximum {max_files} files per batch.",
        )

    max_batch_bytes = int(settings.max_batch_upload_mb or 50) * 1024 * 1024
    total_bytes = 0
    validated_documents: List[Tuple[str, bytes]] = []
    seen_filenames: set[str] = set()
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
        total_bytes += len(content)
        if total_bytes > max_batch_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Total upload batch exceeds maximum limit of {settings.max_batch_upload_mb}MB.",
            )
        validated_documents.append((safe_name, content))

    if not validated_documents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid files provided.",
        )
    return validated_documents


@router.get("/runs", response_model=List[RunSummaryResponse])
async def list_runs(request: Request) -> List[RunSummaryResponse]:
    """List public demonstrations for anonymous evaluators and all runs when authenticated."""
    runs = execution_manager.list_all_runs()
    if not is_request_authenticated(request):
        return [r for r in runs if r.is_demo]
    return runs


@router.post("/runs/clarify", response_model=ClarifyDraftResponse, status_code=status.HTTP_201_CREATED)
async def clarify_run_requirements(
    request: Request,
    brief: str = Form(..., description="One-paragraph requirements brief for the agent"),
    model_provider: str = Form("nemotron", description="LLM provider"),
    model_name: str = Form("nvidia/nemotron-3.5-lightning-30b-a3b", description="Model identifier"),
    files: List[UploadFile] = File(..., description="Corpus documents to stage for clarification"),
    _: None = Depends(verify_mutation_auth),
) -> ClarifyDraftResponse:
    """Validate and stage uploaded documents under a TTL draft and generate <= 5 IntakeInterviewer questions."""
    rate_limiter.check(request, bucket="clarify")
    if not brief or len(brief.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Brief must be a descriptive string of at least 10 characters.",
        )

    validated_documents = await _validate_and_read_uploads(files)

    try:
        return await execution_manager.create_clarification_draft(
            brief=brief.strip(),
            documents=validated_documents,
            model_provider=model_provider,
            model_name=model_name,
        )
    except (SecurityViolationError, ValueError) as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=scrub_secrets(str(val_err)),
        )
    except (ProviderConnectionError, LLMProviderError) as prov_err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=scrub_secrets(str(prov_err)),
        )


@router.post("/runs", response_model=RunStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_run(
    request: Request,
    brief: str = Form(..., description="One-paragraph requirements brief for the agent"),
    run_id: Optional[str] = Form(None, description="Optional custom run identifier"),
    model_provider: str = Form("nemotron", description="LLM provider"),
    model_name: str = Form("nvidia/nemotron-3.5-lightning-30b-a3b", description="Model identifier"),
    max_iterations: int = Form(3, description="Maximum optimization iterations (<=3)"),
    min_eval_cases: int = Form(20, description="Minimum evaluation test cases (>=20)"),
    draft_id: Optional[str] = Form(None, description="Optional pre-staged clarification draft_id"),
    clarification_answers: Optional[str] = Form(None, description="Optional JSON array of ClarificationAnswer dicts"),
    files: Optional[List[UploadFile]] = File(None, description="Corpus documents to ingest"),
    _: None = Depends(verify_mutation_auth),
) -> RunStatusResponse:
    """Launch a new factory run from either a staged clarification draft or direct multipart uploads."""
    rate_limiter.check(request, bucket="runs")
    if not brief or len(brief.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Brief must be a descriptive string of at least 10 characters.",
        )

    parsed_answers: Optional[List[Dict[str, Any]]] = None
    if clarification_answers:
        try:
            loaded = json.loads(clarification_answers)
            if not isinstance(loaded, list):
                raise ValueError("clarification_answers must be a JSON array.")
            parsed_answers = [item for item in loaded if isinstance(item, dict)]
        except Exception as json_err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid clarification_answers JSON: {json_err}",
            )

    if draft_id and draft_id.strip():
        try:
            consumed = execution_manager.consume_clarification_draft(draft_id.strip())
            validated_documents = consumed["documents"]
            draft_meta = consumed["manifest"]
            model_provider = model_provider or draft_meta.get("model_provider", "nemotron")
            model_name = model_name or draft_meta.get("model_name", "nvidia/nemotron-3.5-lightning-30b-a3b")
        except FileNotFoundError as fnf_err:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(fnf_err),
            )
        except DraftExpiredError as exp_err:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail=str(exp_err),
            )
        except ConcurrencyError as conf_err:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=scrub_secrets(str(conf_err)),
            )
        except (SecurityViolationError, ValueError) as val_err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=scrub_secrets(str(val_err)),
            )
    else:
        validated_documents = await _validate_and_read_uploads(files)

    # Sanitize run_id
    assigned_run_id = run_id.strip() if run_id and run_id.strip() else f"run_{uuid.uuid4().hex[:8]}"
    assigned_run_id = execution_manager.sanitize_run_id(assigned_run_id)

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
            clarification_answers=parsed_answers,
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
async def get_run_status(
    run_id: str,
    _: None = Depends(verify_run_read_auth),
) -> RunStatusResponse:
    """Get the live execution progress or completed status of a specific run."""
    status_resp = execution_manager.get_run_status(run_id)
    if not status_resp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{run_id}' not found.",
        )
    return status_resp


@router.post("/runs/{run_id}/resume", response_model=RunStatusResponse)
async def resume_run(
    run_id: str,
    request: Request,
    _: None = Depends(verify_mutation_auth),
) -> RunStatusResponse:
    """Resume an interrupted factory run from its latest persisted checkpoint."""
    rate_limiter.check(request, bucket="resume")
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


@router.post("/runs/{run_id}/cancel", response_model=RunStatusResponse)
async def cancel_run(
    run_id: str,
    _: None = Depends(verify_mutation_auth),
) -> RunStatusResponse:
    """Cancel an active running factory execution and preserve persisted checkpoints cleanly."""
    try:
        return await execution_manager.cancel_run(run_id)
    except FileNotFoundError as fnf_err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(fnf_err),
        )
    except ConcurrencyError as conf_err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=scrub_secrets(str(conf_err)),
        )
