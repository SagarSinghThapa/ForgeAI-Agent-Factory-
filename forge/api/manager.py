"""Run execution and artifact management for ForgeAI REST API."""

import asyncio
import hashlib
import json
import logging
import os
import re
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from forge.core.config import settings
from forge.core.errors import ConcurrencyError, SecurityViolationError
from forge.core.llm.factory import resolve_llm_client
from forge.core.logging import scrub_secrets
from forge.core.security.path_guard import resolve_safe_path
from forge.factory.models import FactoryConfig
from forge.factory.orchestrator import AgentFactoryOrchestrator
from forge.ingestion.pipeline import DocumentIngestionPipeline
from forge.intake.interviewer import IntakeInterviewer
from forge.api.models import (
    ClarificationQuestionItem,
    ClarifyDraftFileItem,
    ClarifyDraftResponse,
    RunSummaryResponse,
    RunStatusResponse,
)
from forge.api.persistence import PersistenceStore


class DraftExpiredError(ValueError):
    """Raised when a clarification draft has exceeded its TTL."""


def validate_upload_filename(raw_filename: str) -> str:
    """Validate and return a safe basename for an uploaded file, blocking traversal attempts."""
    if not raw_filename or not raw_filename.strip():
        raise SecurityViolationError("Uploaded filename cannot be empty.")
    if "\x00" in raw_filename:
        raise SecurityViolationError("Invalid null byte in uploaded filename.")
    if raw_filename.startswith(("/", "\\")) or re.match(r"^[a-zA-Z]:", raw_filename):
        raise SecurityViolationError(f"Absolute or drive-qualified upload path rejected: '{raw_filename}'.")

    normalized = raw_filename.replace("\\", "/")
    parts = [p for p in normalized.split("/") if p]
    if not parts or any(part in {".", ".."} for part in parts):
        raise SecurityViolationError(f"Path traversal sequence rejected in filename: '{raw_filename}'.")

    clean_name = parts[-1].strip()
    if not clean_name or clean_name in {".", ".."}:
        raise SecurityViolationError(f"Unsafe upload filename rejected: '{raw_filename}'.")
    return clean_name

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEMO_DIR = REPO_ROOT / "artifacts" / "demonstrations"
RUNS_DIR = settings.resolve_runs_dir(REPO_ROOT)
DRAFTS_DIR = settings.resolve_drafts_dir(REPO_ROOT)
DRAFT_TTL_SECONDS = 3600


class RunExecutionManager:
    """Manages active background factory executions and persisted artifact locations."""

    def __init__(self, persistence: Optional[PersistenceStore] = None):
        self.active_runs: Dict[str, Dict[str, Any]] = {}
        self._run_locks: Dict[str, asyncio.Lock] = {}
        self.worker_instance_id = uuid.uuid4().hex[:12]
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
        self.persistence = persistence or PersistenceStore()

    def _get_run_lock(self, clean_id: str) -> asyncio.Lock:
        lock = self._run_locks.get(clean_id)
        if lock is None:
            lock = asyncio.Lock()
            self._run_locks[clean_id] = lock
        return lock

    def reconcile_startup_state(self) -> Dict[str, Any]:
        """Reconcile interrupted runs and expired drafts safely on startup without trusting stale PIDs."""
        reconciled_ids = set(self.persistence.reconcile_interrupted_runs(self.worker_instance_id))
        now_iso = datetime.now(timezone.utc).isoformat()
        msg = "Server restarted while run was in progress; resume from latest checkpoint."

        if RUNS_DIR.exists():
            for d in RUNS_DIR.iterdir():
                if not d.is_dir():
                    continue
                status_file = d / "run_status.json"
                if not status_file.exists():
                    continue
                try:
                    st = json.loads(status_file.read_text(encoding="utf-8"))
                except Exception:
                    continue

                run_id = d.name
                active = self.active_runs.get(run_id)
                is_live_in_process = bool(active and active.get("task") and not active["task"].done())
                if st.get("status") == "running" and not is_live_in_process:
                    st["status"] = "interrupted"
                    st["error"] = st.get("error") or msg
                    st["worker_instance_id"] = self.worker_instance_id
                    st["updated_at"] = now_iso
                    status_file.write_text(json.dumps(st, indent=2), encoding="utf-8")

                    brief_excerpt = str(st.get("brief", ""))[:240]
                    self.persistence.upsert_run(
                        run_id=run_id,
                        status="interrupted",
                        worker_instance_id=self.worker_instance_id,
                        model_provider=st.get("model_provider"),
                        model_name=st.get("model_name"),
                        max_iterations=int(st.get("max_iterations", 3)),
                        min_eval_cases=int(st.get("min_eval_cases", 20)),
                        brief_excerpt=brief_excerpt,
                        error=st["error"],
                        created_at=st.get("created_at"),
                    )
                    lock_file = d / ".factory.lock"
                    if lock_file.exists():
                        lock_file.unlink(missing_ok=True)
                    reconciled_ids.add(run_id)

        expired_drafts = self.cleanup_expired_drafts()
        return {"reconciled_runs": sorted(reconciled_ids), "expired_drafts": expired_drafts}

    @staticmethod
    def _extract_manifest_telemetry(manifest_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract optional execution/provider telemetry fields without fabrication."""
        cfg = manifest_data.get("config", {}) or {}
        return {
            "execution_mode": manifest_data.get("execution_mode"),
            "provider": manifest_data.get("provider") or cfg.get("model_provider"),
            "model_name": manifest_data.get("model_name") or cfg.get("model_name"),
            "llm_calls_count": manifest_data.get("llm_calls_count"),
            "retry_count": manifest_data.get("retry_count"),
            "llm_latency_ms": manifest_data.get("llm_latency_ms"),
            "token_usage": manifest_data.get("token_usage") or None,
            "fallback_used": manifest_data.get("fallback_used"),
        }

    def cleanup_expired_drafts(self) -> int:
        """Remove expired staged clarification drafts older than DRAFT_TTL_SECONDS."""
        if not DRAFTS_DIR.exists():
            return 0
        removed = 0
        now = datetime.now(timezone.utc)
        for d in list(DRAFTS_DIR.iterdir()):
            if not d.is_dir():
                continue
            manifest_path = d / "draft_manifest.json"
            expired = False
            if not manifest_path.exists():
                expired = (now.timestamp() - d.stat().st_mtime) > DRAFT_TTL_SECONDS
            else:
                try:
                    data = json.loads(manifest_path.read_text(encoding="utf-8"))
                    exp_raw = data.get("expires_at")
                    if exp_raw:
                        exp_dt = datetime.fromisoformat(exp_raw)
                        if exp_dt.tzinfo is None:
                            exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                        expired = now > exp_dt
                except Exception:
                    expired = True
            if expired:
                shutil.rmtree(d, ignore_errors=True)
                self.persistence.delete_draft(d.name)
                removed += 1
        self.persistence.delete_expired_drafts(now.isoformat())
        return removed

    async def create_clarification_draft(
        self,
        brief: str,
        documents: List[Tuple[str, bytes]],
        model_provider: str = "nemotron",
        model_name: str = "nvidia/nemotron-3.5-lightning-30b-a3b",
    ) -> ClarifyDraftResponse:
        """Validate uploads once, stage corpus under a TTL draft, and generate <= 5 IntakeInterviewer questions."""
        self.cleanup_expired_drafts()

        validated_uploads: List[Tuple[str, bytes, str]] = []
        seen_names: set[str] = set()
        for filename, content in documents:
            safe_filename = validate_upload_filename(filename)
            folded = safe_filename.lower()
            if folded in seen_names:
                raise ValueError(
                    f"Duplicate filename '{safe_filename}' in upload batch; refusing to overwrite."
                )
            seen_names.add(folded)
            sha = hashlib.sha256(content).hexdigest()
            validated_uploads.append((safe_filename, content, sha))

        # Strictly resolve requested provider BEFORE generating questions
        llm_client = resolve_llm_client(provider=model_provider, model_name=model_name, strict=True)

        draft_id = f"draft_{uuid.uuid4().hex[:10]}"
        draft_dir = resolve_safe_path(draft_id, allowed_root=DRAFTS_DIR)
        docs_dir = resolve_safe_path("documents", allowed_root=draft_dir)
        docs_dir.mkdir(parents=True, exist_ok=True)

        file_items: List[ClarifyDraftFileItem] = []
        try:
            for safe_filename, content, sha in validated_uploads:
                doc_path = resolve_safe_path(safe_filename, allowed_root=docs_dir)
                doc_path.write_bytes(content)
                file_items.append(
                    ClarifyDraftFileItem(
                        filename=safe_filename,
                        size_bytes=len(content),
                        sha256_hash=sha,
                    )
                )

            ingestion = DocumentIngestionPipeline(base_dir=docs_dir).ingest_directory(docs_dir)
            if not ingestion.chunks or ingestion.total_docs == 0:
                raise ValueError(
                    "Uploaded corpus produced 0 indexed chunks; provide readable non-empty documents before clarification."
                )

            doc_names = ", ".join(sorted(f.filename for f in file_items))
            docs_summary = f"{len(file_items)} uploaded documents ({len(ingestion.chunks)} indexed chunks): {doc_names}"

            interviewer = IntakeInterviewer(llm_client=llm_client)
            questions = await interviewer.generate_questions_async(
                brief=brief,
                documents_summary=docs_summary,
            )
        except Exception:
            shutil.rmtree(draft_dir, ignore_errors=True)
            raise

        now = datetime.now(timezone.utc)
        expires_at = (now + timedelta(seconds=DRAFT_TTL_SECONDS)).isoformat()
        q_items = [
            ClarificationQuestionItem(
                question_id=q.question_id,
                question=q.question,
                rationale=q.rationale,
                default_answer=q.default_answer,
                category=q.category,
            )
            for q in questions[: IntakeInterviewer.MAX_QUESTIONS_CEILING]
        ]

        manifest_payload = {
            "draft_id": draft_id,
            "created_at": now.isoformat(),
            "expires_at": expires_at,
            "consumed": False,
            "brief": brief,
            "model_provider": model_provider,
            "model_name": model_name,
            "files": [f.model_dump() for f in file_items],
            "total_chunks": len(ingestion.chunks),
            "questions": [q.model_dump() for q in q_items],
        }
        (draft_dir / "draft_manifest.json").write_text(json.dumps(manifest_payload, indent=2), encoding="utf-8")
        self.persistence.record_draft(
            draft_id=draft_id,
            brief=brief,
            model_provider=model_provider,
            model_name=model_name,
            expires_at=expires_at,
            created_at=now.isoformat(),
        )

        return ClarifyDraftResponse(
            draft_id=draft_id,
            created_at=now.isoformat(),
            expires_at=expires_at,
            brief=brief,
            model_provider=model_provider,
            model_name=model_name,
            files=file_items,
            total_chunks=len(ingestion.chunks),
            questions=q_items,
            provider_status="online",
        )

    def consume_clarification_draft(self, draft_id: str) -> Dict[str, Any]:
        """Atomically validate and consume a staged clarification draft so it cannot be launched twice."""
        clean_draft_id = self.sanitize_run_id(draft_id)
        draft_dir = resolve_safe_path(clean_draft_id, allowed_root=DRAFTS_DIR)
        manifest_path = draft_dir / "draft_manifest.json"
        if not draft_dir.exists() or not manifest_path.exists():
            raise FileNotFoundError(f"Clarification draft '{clean_draft_id}' not found or already cleaned up.")

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        exp_raw = manifest.get("expires_at")
        if exp_raw:
            exp_dt = datetime.fromisoformat(exp_raw)
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) > exp_dt:
                shutil.rmtree(draft_dir, ignore_errors=True)
                raise DraftExpiredError(f"Clarification draft '{clean_draft_id}' has expired. Please re-submit your brief.")

        if manifest.get("consumed"):
            raise ConcurrencyError(
                f"Clarification draft '{clean_draft_id}' was already submitted to start a run."
            )

        db_draft = self.persistence.get_draft(clean_draft_id)
        if db_draft and not self.persistence.mark_draft_consumed(clean_draft_id):
            raise ConcurrencyError(
                f"Clarification draft '{clean_draft_id}' was already submitted to start a run."
            )

        docs_dir = resolve_safe_path("documents", allowed_root=draft_dir)
        documents: List[Tuple[str, bytes]] = []
        for file_meta in manifest.get("files", []):
            fname = validate_upload_filename(str(file_meta.get("filename", "")))
            doc_path = resolve_safe_path(fname, allowed_root=docs_dir)
            if not doc_path.exists():
                raise FileNotFoundError(f"Staged draft document '{fname}' is missing.")
            documents.append((fname, doc_path.read_bytes()))

        manifest["consumed"] = True
        manifest["consumed_at"] = datetime.now(timezone.utc).isoformat()
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        return {
            "draft_id": clean_draft_id,
            "draft_dir": draft_dir,
            "documents": documents,
            "manifest": manifest,
        }

    def sanitize_run_id(self, raw_id: str) -> str:
        """Sanitize run_id to prevent path traversal or shell injection."""
        clean = re.sub(r"[^a-zA-Z0-9_\-]", "_", raw_id.strip())
        return clean or f"run_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

    def locate_run_dir(self, run_id: str) -> Optional[Path]:
        """Locate the root directory for a given run ID."""
        clean_id = self.sanitize_run_id(run_id)

        # 1. Check in artifacts/runs/
        cand = RUNS_DIR / clean_id
        if cand.exists() and cand.is_dir():
            return cand

        # 2. Check in artifacts/demonstrations/
        cand = DEMO_DIR / clean_id
        if cand.exists() and cand.is_dir():
            return cand

        # 3. Check for demo name without prefix
        for d in DEMO_DIR.iterdir():
            if d.is_dir() and (d.name == clean_id or clean_id in d.name):
                return d

        return None

    def list_all_runs(self) -> List[RunSummaryResponse]:
        """List all completed and in-flight factory runs."""
        summaries: List[RunSummaryResponse] = []
        seen_ids = set()

        # 1. First include active/in-flight runs
        for run_id, info in self.active_runs.items():
            seen_ids.add(run_id)
            status = info.get("status", "running")
            config = info.get("config")
            brief_excerpt = config.brief[:120] if config else ""
            summaries.append(
                RunSummaryResponse(
                    run_id=run_id,
                    title=run_id.replace("_", " ").title(),
                    brief_excerpt=brief_excerpt,
                    created_at=info.get("start_time", datetime.utcnow().isoformat()),
                    status=status,
                    is_demo=False,
                    provider=config.model_provider if config else None,
                    model_name=config.model_name if config else None,
                )
            )

        # 2. Scan artifacts/demonstrations/
        if DEMO_DIR.exists():
            for d in sorted(DEMO_DIR.iterdir()):
                if not d.is_dir() or d.name in seen_ids:
                    continue
                manifest_path = d / "manifest.json"
                if manifest_path.exists():
                    seen_ids.add(d.name)
                    try:
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            m = json.load(f)
                        brief_file = d / "BRIEF.md"
                        brief_excerpt = ""
                        if brief_file.exists():
                            with open(brief_file, "r", encoding="utf-8") as f:
                                brief_excerpt = f.read()[:120].strip()

                        raw_status = m.get("status", "completed")
                        status_norm = "completed" if raw_status in ["success", "completed"] else raw_status
                        dev_rate = m.get("final_dev_pass_rate")
                        ho_rate = m.get("held_out_pass_rate")
                        verdict = m.get("readiness_verdict")
                        if verdict is None or dev_rate is None or ho_rate is None:
                            qr_path = d / "quality_report.json"
                            if qr_path.exists():
                                try:
                                    with open(qr_path, "r", encoding="utf-8") as qf:
                                        qr = json.load(qf)
                                    verdict = verdict or qr.get("readiness_verdict")
                                    dev_rate = dev_rate if dev_rate is not None else qr.get("final_dev_pass_rate")
                                    ho_rate = ho_rate if ho_rate is not None else qr.get("held_out_pass_rate")
                                except Exception:
                                    pass

                        tel = self._extract_manifest_telemetry(m)
                        summaries.append(
                            RunSummaryResponse(
                                run_id=d.name,
                                title=d.name.replace("_", " ").title(),
                                brief_excerpt=brief_excerpt,
                                created_at=m.get("timestamp", ""),
                                status=status_norm,
                                dev_pass_rate=dev_rate,
                                held_out_pass_rate=ho_rate,
                                readiness_verdict=verdict,
                                artifacts_count=len(m.get("artifacts", [])),
                                is_demo=True,
                                **tel,
                            )
                        )
                    except Exception as e:
                        logger.warning(f"Failed to read manifest for {d.name}: {e}")

        # 3. Scan artifacts/runs/
        if RUNS_DIR.exists():
            for d in sorted(RUNS_DIR.iterdir()):
                if not d.is_dir() or d.name in seen_ids:
                    continue
                manifest_path = d / "manifest.json"
                status_path = d / "run_status.json"
                status = "completed"
                dev_rate = None
                ho_rate = None
                verdict = None
                art_count = 0
                created_at = ""
                brief_excerpt = ""

                brief_file = d / "BRIEF.md"
                if brief_file.exists():
                    try:
                        with open(brief_file, "r", encoding="utf-8") as f:
                            brief_excerpt = f.read()[:120].strip()
                    except Exception:
                        pass

                tel: Dict[str, Any] = {}
                if manifest_path.exists():
                    try:
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            m = json.load(f)
                        status = m.get("status", "completed")
                        dev_rate = m.get("final_dev_pass_rate")
                        ho_rate = m.get("held_out_pass_rate")
                        verdict = m.get("readiness_verdict")
                        art_count = len(m.get("artifacts", []))
                        created_at = m.get("timestamp", "")
                        tel = self._extract_manifest_telemetry(m)
                        if verdict is None or dev_rate is None or ho_rate is None:
                            qr_path = d / "quality_report.json"
                            if qr_path.exists():
                                try:
                                    with open(qr_path, "r", encoding="utf-8") as qf:
                                        qr = json.load(qf)
                                    verdict = verdict or qr.get("readiness_verdict")
                                    dev_rate = dev_rate if dev_rate is not None else qr.get("final_dev_pass_rate")
                                    ho_rate = ho_rate if ho_rate is not None else qr.get("held_out_pass_rate")
                                except Exception:
                                    pass
                    except Exception:
                        pass
                elif status_path.exists():
                    try:
                        with open(status_path, "r", encoding="utf-8") as f:
                            st = json.load(f)
                        status = st.get("status", "running")
                        created_at = st.get("created_at", "")
                        tel = {
                            "provider": st.get("model_provider"),
                            "model_name": st.get("model_name"),
                        }
                    except Exception:
                        pass

                summaries.append(
                    RunSummaryResponse(
                        run_id=d.name,
                        title=d.name.replace("_", " ").title(),
                        brief_excerpt=brief_excerpt,
                        created_at=created_at or datetime.utcnow().isoformat(),
                        status=status,
                        dev_pass_rate=dev_rate,
                        held_out_pass_rate=ho_rate,
                        readiness_verdict=verdict,
                        artifacts_count=art_count,
                        is_demo=False,
                        **tel,
                    )
                )

        return summaries

    def get_run_status(self, run_id: str) -> Optional[RunStatusResponse]:
        """Get live or persisted status of a specific run."""
        clean_id = self.sanitize_run_id(run_id)

        # 1. Check in-memory active runs
        if clean_id in self.active_runs:
            info = self.active_runs[clean_id]
            orchestrator: AgentFactoryOrchestrator = info.get("orchestrator")
            stages_list = []
            current_stage = "INITIALIZING"
            stage_idx = 0
            err = info.get("error")

            telemetries = getattr(orchestrator, "stage_telemetries", None)
            if telemetries is None:
                telemetries = getattr(orchestrator, "telemetry", None)
            if telemetries:
                for s in telemetries:
                    stages_list.append(s.model_dump() if hasattr(s, "model_dump") else s)
                if stages_list:
                    current_stage = str(stages_list[-1].get("stage", "RUNNING")).upper()
                    stage_idx = min(int(stages_list[-1].get("stage_index", len(stages_list))), 9)

            cfg = info.get("config")
            return RunStatusResponse(
                run_id=clean_id,
                status=info.get("status", "running"),
                current_stage=current_stage,
                stage_index=stage_idx,
                stages=stages_list,
                error=err,
                provider=cfg.model_provider if cfg else None,
                model_name=cfg.model_name if cfg else None,
            )

        # 2. Check disk artifacts
        run_dir = self.locate_run_dir(clean_id)
        if not run_dir:
            return None

        manifest_path = run_dir / "manifest.json"
        if manifest_path.exists():
            with open(manifest_path, "r", encoding="utf-8") as f:
                m = json.load(f)
            stages = m.get("stages", [])
            raw_status = m.get("status", "completed")
            status_norm = "completed" if raw_status in ["success", "completed"] else raw_status
            dev_rate = m.get("final_dev_pass_rate")
            ho_rate = m.get("held_out_pass_rate")
            verdict = m.get("readiness_verdict")
            if verdict is None or dev_rate is None or ho_rate is None:
                qr_path = run_dir / "quality_report.json"
                if qr_path.exists():
                    try:
                        with open(qr_path, "r", encoding="utf-8") as qf:
                            qr = json.load(qf)
                        verdict = verdict or qr.get("readiness_verdict")
                        dev_rate = dev_rate if dev_rate is not None else qr.get("final_dev_pass_rate")
                        ho_rate = ho_rate if ho_rate is not None else qr.get("held_out_pass_rate")
                    except Exception:
                        pass

            tel = self._extract_manifest_telemetry(m)
            chk_dir = run_dir / "checkpoints"
            has_checkpoints = bool(chk_dir.exists() and list(chk_dir.glob("stage_*.json")))
            return RunStatusResponse(
                run_id=clean_id,
                status=status_norm,
                current_stage="COMPLETE",
                stage_index=len(stages) or 9,
                total_stages=9,
                stages=stages,
                artifacts_count=len(m.get("artifacts", [])),
                can_resume=(status_norm in {"failed", "cancelled", "interrupted"}) and has_checkpoints,
                dev_pass_rate=dev_rate,
                held_out_pass_rate=ho_rate,
                readiness_verdict=verdict,
                error=m.get("error"),
                **tel,
            )

        # 3. Check checkpoints if incomplete
        chk_dir = run_dir / "checkpoints"
        stages_list = []
        if chk_dir.exists():
            chk_files = sorted(chk_dir.glob("stage_*.json"))
            for cf in chk_files:
                try:
                    with open(cf, "r", encoding="utf-8") as f:
                        chk = json.load(f)
                    tel = chk.get("telemetry", {})
                    stages_list.append(tel)
                except Exception:
                    pass

        status_file = run_dir / "run_status.json"
        status_val = "running" if stages_list else "pending"
        err_val = None
        if status_file.exists():
            try:
                with open(status_file, "r", encoding="utf-8") as f:
                    st = json.load(f)
                status_val = st.get("status", status_val)
                err_val = st.get("error")
            except Exception:
                pass

        return RunStatusResponse(
            run_id=clean_id,
            status=status_val,
            current_stage=stages_list[-1].get("stage", "PENDING") if stages_list else "PENDING",
            stage_index=len(stages_list),
            total_stages=9,
            stages=stages_list,
            can_resume=(status_val in {"failed", "cancelled", "interrupted"}) and bool(stages_list),
            error=err_val,
        )

    async def start_run(
        self,
        run_id: str,
        brief: str,
        documents: List[Tuple[str, bytes]],
        model_provider: str = "nemotron",
        model_name: str = "nvidia/nemotron-3.5-lightning-30b-a3b",
        max_iterations: int = 3,
        min_eval_cases: int = 20,
        clarification_answers: Optional[List[Dict[str, Any]]] = None,
    ) -> RunStatusResponse:
        """Start a factory run in a background task with per-run locking and atomic pre-validation."""
        clean_id = self.sanitize_run_id(run_id)
        async with self._get_run_lock(clean_id):
            # 1. Prevent concurrent execution against the same run_id & enforce global concurrency cap
            existing_active = self.active_runs.get(clean_id)
            if existing_active and existing_active.get("status") == "running":
                raise ConcurrencyError(f"Run '{clean_id}' is already executing.")
            active_count = sum(
                1 for info in self.active_runs.values() if info.get("status") == "running"
            )
            if active_count >= int(settings.max_concurrent_runs or 2):
                raise ConcurrencyError(
                    f"Maximum concurrent active runs ({settings.max_concurrent_runs}) reached; retry shortly."
                )

            # 2. Validate ALL filenames and detect duplicates BEFORE creating directories or writing files
            validated_uploads: List[Tuple[str, bytes]] = []
            seen_names: set[str] = set()
            for filename, content in documents:
                safe_filename = validate_upload_filename(filename)
                folded = safe_filename.lower()
                if folded in seen_names:
                    raise ValueError(
                        f"Duplicate filename '{safe_filename}' in upload batch; refusing to overwrite."
                    )
                seen_names.add(folded)
                validated_uploads.append((safe_filename, content))

            # 3. Enforce run isolation and prevent silently overwriting existing run files
            run_dir = resolve_safe_path(clean_id, allowed_root=RUNS_DIR)
            if run_dir.exists() and (
                (run_dir / "manifest.json").exists()
                or (run_dir / "run_status.json").exists()
                or ((run_dir / "documents").exists() and any((run_dir / "documents").iterdir()))
            ):
                raise FileExistsError(
                    f"Run directory for '{clean_id}' already exists and contains artifacts; refusing to overwrite."
                )

            # 4. Strictly resolve the requested LLM client BEFORE creating run directories/files
            llm_client = resolve_llm_client(provider=model_provider, model_name=model_name, strict=True)

            docs_dir = resolve_safe_path("documents", allowed_root=run_dir)
            docs_dir.mkdir(parents=True, exist_ok=True)

            brief_file = resolve_safe_path("BRIEF.md", allowed_root=run_dir)
            with open(brief_file, "w", encoding="utf-8") as f:
                f.write(brief)

            for safe_filename, content in validated_uploads:
                doc_path = resolve_safe_path(safe_filename, allowed_root=docs_dir)
                if doc_path.exists():
                    raise FileExistsError(
                        f"Document '{doc_path.name}' already exists in '{docs_dir}'; refusing to overwrite."
                    )
                with open(doc_path, "wb") as f:
                    f.write(content)

            created_at = datetime.now(timezone.utc).isoformat()
            status_payload = {
                "run_id": clean_id,
                "status": "running",
                "worker_instance_id": self.worker_instance_id,
                "created_at": created_at,
                "brief": brief,
                "document_count": len(validated_uploads),
                "model_provider": model_provider,
                "model_name": model_name,
                "max_iterations": max_iterations,
                "min_eval_cases": min_eval_cases,
            }
            with open(run_dir / "run_status.json", "w", encoding="utf-8") as f:
                json.dump(status_payload, f, indent=2)

            self.persistence.upsert_run(
                run_id=clean_id,
                status="running",
                worker_instance_id=self.worker_instance_id,
                model_provider=model_provider,
                model_name=model_name,
                max_iterations=max_iterations,
                min_eval_cases=min_eval_cases,
                brief_excerpt=brief[:240],
                created_at=created_at,
            )

            config = FactoryConfig(
                brief=brief,
                documents_dir=docs_dir,
                output_dir=run_dir,
                model_provider=model_provider,
                model_name=model_name,
                max_iterations=max_iterations,
                unattended=not bool(clarification_answers),
                min_eval_cases=min_eval_cases,
                clarification_answers=clarification_answers or [],
            )

            orchestrator = AgentFactoryOrchestrator(config=config, run_id=clean_id, llm_client=llm_client)
            return self._launch_orchestrator_task(clean_id, run_dir, config, orchestrator, status_payload, resume=False)

    async def resume_run(self, run_id: str) -> RunStatusResponse:
        """Resume an interrupted, cancelled, or failed factory run from its latest checkpoint."""
        clean_id = self.sanitize_run_id(run_id)
        async with self._get_run_lock(clean_id):
            existing_active = self.active_runs.get(clean_id)
            if existing_active and existing_active.get("status") == "running":
                raise ConcurrencyError(f"Run '{clean_id}' is already executing.")
            active_count = sum(
                1 for info in self.active_runs.values() if info.get("status") == "running"
            )
            if active_count >= int(settings.max_concurrent_runs or 2):
                raise ConcurrencyError(
                    f"Maximum concurrent active runs ({settings.max_concurrent_runs}) reached; retry shortly."
                )

            run_dir = self.locate_run_dir(clean_id)
            if not run_dir:
                raise FileNotFoundError(f"Run '{run_id}' not found.")

            chk_dir = run_dir / "checkpoints"
            if not chk_dir.exists() or not list(chk_dir.glob("stage_*.json")):
                raise ValueError(f"No checkpoints found to resume run '{run_id}'.")

            brief = ""
            brief_file = run_dir / "BRIEF.md"
            if brief_file.exists():
                brief = brief_file.read_text(encoding="utf-8")

            status_payload: Dict[str, Any] = {
                "run_id": clean_id,
                "status": "running",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "brief": brief,
            }
            status_file = run_dir / "run_status.json"
            if status_file.exists():
                try:
                    status_payload = json.loads(status_file.read_text(encoding="utf-8"))
                except Exception:
                    pass

            persisted_provider = status_payload.get("model_provider")
            persisted_model = status_payload.get("model_name")
            if not persisted_provider and (run_dir / "manifest.json").exists():
                try:
                    m_cfg = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8")).get("config", {})
                    persisted_provider = m_cfg.get("model_provider")
                    persisted_model = persisted_model or m_cfg.get("model_name")
                except Exception:
                    pass

            model_provider = persisted_provider or "nemotron"
            model_name = persisted_model or (
                "nvidia/nemotron-3.5-lightning-30b-a3b" if model_provider == "nemotron" else "llama3.2:3b"
            )
            max_iterations = int(status_payload.get("max_iterations", 3))
            min_eval_cases = int(status_payload.get("min_eval_cases", 20))

            llm_client = resolve_llm_client(provider=model_provider, model_name=model_name, strict=True)

            status_payload["status"] = "running"
            status_payload["error"] = None
            status_payload["worker_instance_id"] = self.worker_instance_id
            status_payload["model_provider"] = model_provider
            status_payload["model_name"] = model_name
            with open(status_file, "w", encoding="utf-8") as f:
                json.dump(status_payload, f, indent=2)

            self.persistence.upsert_run(
                run_id=clean_id,
                status="running",
                worker_instance_id=self.worker_instance_id,
                model_provider=model_provider,
                model_name=model_name,
                max_iterations=max_iterations,
                min_eval_cases=min_eval_cases,
                brief_excerpt=brief[:240],
                error=None,
                created_at=status_payload.get("created_at"),
            )

            # Clear any leftover stale lock file inside run_dir before launching recovery
            stale_lock = run_dir / ".factory.lock"
            if stale_lock.exists():
                stale_lock.unlink(missing_ok=True)

            config = FactoryConfig(
                brief=brief,
                documents_dir=run_dir / "documents",
                output_dir=run_dir,
                model_provider=model_provider,
                model_name=model_name,
                max_iterations=max_iterations,
                unattended=True,
                min_eval_cases=min_eval_cases,
            )
            orchestrator = AgentFactoryOrchestrator(config=config, run_id=clean_id, llm_client=llm_client)
            return self._launch_orchestrator_task(clean_id, run_dir, config, orchestrator, status_payload, resume=True)

    async def cancel_run(self, run_id: str) -> RunStatusResponse:
        """Cancel a running background factory task cleanly under per-run lock protection."""
        clean_id = self.sanitize_run_id(run_id)
        async with self._get_run_lock(clean_id):
            info = self.active_runs.get(clean_id)
            run_dir = self.locate_run_dir(clean_id)
            if not info and not run_dir:
                raise FileNotFoundError(f"Run '{run_id}' not found.")

            if not info or info.get("status") != "running":
                raise ConcurrencyError(f"Run '{clean_id}' is not currently running and cannot be cancelled.")

            task: Optional[asyncio.Task] = info.get("task")
            orchestrator: Optional[AgentFactoryOrchestrator] = info.get("orchestrator")
            if task and not task.done():
                task.cancel()
                try:
                    await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), timeout=5.0)
                except asyncio.TimeoutError:
                    logger.warning(f"Bounded cancellation wait exceeded 5.0s for '{clean_id}'.")

            if orchestrator is not None and hasattr(orchestrator, "recovery"):
                try:
                    orchestrator.recovery.release_lock()
                except Exception:
                    pass

            info["status"] = "cancelled"
            info["error"] = "Factory run was cancelled by user."
            self.persistence.upsert_run(
                run_id=clean_id,
                status="cancelled",
                worker_instance_id=self.worker_instance_id,
                error=info["error"],
            )
            if run_dir:
                status_file = run_dir / "run_status.json"
                payload: Dict[str, Any] = {}
                if status_file.exists():
                    try:
                        payload = json.loads(status_file.read_text(encoding="utf-8"))
                    except Exception:
                        pass
                payload.update({
                    "run_id": clean_id,
                    "status": "cancelled",
                    "error": info["error"],
                })
                status_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

            return self.get_run_status(clean_id) or RunStatusResponse(
                run_id=clean_id,
                status="cancelled",
                current_stage="CANCELLED",
                error=info["error"],
            )

    def _launch_orchestrator_task(
        self,
        clean_id: str,
        run_dir: Path,
        config: FactoryConfig,
        orchestrator: AgentFactoryOrchestrator,
        status_payload: Dict[str, Any],
        resume: bool = False,
    ) -> RunStatusResponse:
        """Schedule factory run/resume execution in a tracked background task."""

        async def _worker():
            try:
                action_label = "resuming" if resume else "starting"
                logger.info(f"Factory run {action_label} for {clean_id}")
                coro = orchestrator.resume() if resume else orchestrator.run()
                timeout_sec = float(settings.factory_run_timeout_seconds or 600.0)
                manifest = await asyncio.wait_for(coro, timeout=timeout_sec)
                self.active_runs[clean_id]["status"] = "completed"
                self.active_runs[clean_id]["manifest"] = manifest
                status_payload["status"] = "completed"
                status_payload["error"] = None
            except asyncio.TimeoutError:
                err_msg = f"Factory run exceeded wall-clock timeout ({settings.factory_run_timeout_seconds}s)."
                logger.error(f"Factory run timed out for {clean_id}: {err_msg}")
                self.active_runs[clean_id]["status"] = "failed"
                self.active_runs[clean_id]["error"] = err_msg
                status_payload["status"] = "failed"
                status_payload["error"] = err_msg
            except asyncio.CancelledError:
                self.active_runs[clean_id]["status"] = "cancelled"
                self.active_runs[clean_id]["error"] = "Factory run was cancelled."
                status_payload["status"] = "cancelled"
                status_payload["error"] = "Factory run was cancelled."
                raise
            except Exception as e:
                safe_err = scrub_secrets(str(e))
                logger.error(f"Factory run failed for {clean_id}: {safe_err}", exc_info=True)
                self.active_runs[clean_id]["status"] = "failed"
                self.active_runs[clean_id]["error"] = safe_err
                status_payload["status"] = "failed"
                status_payload["error"] = safe_err
            finally:
                try:
                    with open(run_dir / "run_status.json", "w", encoding="utf-8") as f:
                        json.dump(status_payload, f, indent=2)
                except Exception:
                    pass
                try:
                    self.persistence.upsert_run(
                        run_id=clean_id,
                        status=status_payload.get("status", "failed"),
                        worker_instance_id=self.worker_instance_id,
                        model_provider=config.model_provider,
                        model_name=config.model_name,
                        max_iterations=config.max_iterations,
                        min_eval_cases=config.min_eval_cases,
                        brief_excerpt=config.brief[:240],
                        error=status_payload.get("error"),
                        created_at=status_payload.get("created_at"),
                    )
                except Exception:
                    pass

        task = asyncio.create_task(_worker())
        self.active_runs[clean_id] = {
            "task": task,
            "orchestrator": orchestrator,
            "config": config,
            "status": "running",
            "start_time": datetime.utcnow().isoformat(),
            "error": None,
        }

        return RunStatusResponse(
            run_id=clean_id,
            status="running",
            current_stage="RESUMING" if resume else "INGESTION",
            stage_index=1 if resume else 0,
            total_stages=9,
            stages=[],
        )


# Global singleton manager instance
execution_manager = RunExecutionManager()
