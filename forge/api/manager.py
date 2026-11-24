"""Run execution and artifact management for ForgeAI REST API."""

import asyncio
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from forge.factory.models import FactoryConfig
from forge.factory.orchestrator import AgentFactoryOrchestrator
from forge.api.models import RunSummaryResponse, RunStatusResponse

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEMO_DIR = REPO_ROOT / "artifacts" / "demonstrations"
RUNS_DIR = REPO_ROOT / "artifacts" / "runs"


class RunExecutionManager:
    """Manages active background factory executions and persisted artifact locations."""

    def __init__(self):
        self.active_runs: Dict[str, Dict[str, Any]] = {}
        RUNS_DIR.mkdir(parents=True, exist_ok=True)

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

            if orchestrator and hasattr(orchestrator, "telemetry"):
                for s in orchestrator.telemetry:
                    stages_list.append(s.model_dump() if hasattr(s, "model_dump") else s)
                if stages_list:
                    current_stage = stages_list[-1].get("stage", "RUNNING")
                    stage_idx = len(stages_list)

            return RunStatusResponse(
                run_id=clean_id,
                status=info.get("status", "running"),
                current_stage=current_stage,
                stage_index=stage_idx,
                stages=stages_list,
                error=err,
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

            return RunStatusResponse(
                run_id=clean_id,
                status=status_norm,
                current_stage="COMPLETE",
                stage_index=len(stages) or 9,
                total_stages=9,
                stages=stages,
                artifacts_count=len(m.get("artifacts", [])),
                dev_pass_rate=dev_rate,
                held_out_pass_rate=ho_rate,
                readiness_verdict=verdict,
                error=m.get("error"),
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
            error=err_val,
        )

    async def start_run(
        self,
        run_id: str,
        brief: str,
        documents: List[Tuple[str, bytes]],
        model_provider: str = "ollama",
        model_name: str = "llama3.2:3b",
        max_iterations: int = 3,
        min_eval_cases: int = 20,
    ) -> RunStatusResponse:
        """Start an unattended factory run in a background task."""
        clean_id = self.sanitize_run_id(run_id)
        run_dir = RUNS_DIR / clean_id
        docs_dir = run_dir / "documents"
        docs_dir.mkdir(parents=True, exist_ok=True)

        # Write BRIEF.md
        brief_file = run_dir / "BRIEF.md"
        with open(brief_file, "w", encoding="utf-8") as f:
            f.write(brief)

        # Write uploaded documents
        for filename, content in documents:
            # sanitize filename
            safe_filename = Path(filename).name
            doc_path = docs_dir / safe_filename
            with open(doc_path, "wb") as f:
                f.write(content)

        # Save initial run_status.json
        status_payload = {
            "run_id": clean_id,
            "status": "running",
            "created_at": datetime.utcnow().isoformat(),
            "brief": brief,
            "document_count": len(documents),
        }
        with open(run_dir / "run_status.json", "w", encoding="utf-8") as f:
            json.dump(status_payload, f, indent=2)

        config = FactoryConfig(
            brief=brief,
            documents_dir=docs_dir,
            output_dir=run_dir,
            model_provider=model_provider,
            model_name=model_name,
            max_iterations=max_iterations,
            unattended=True,
            min_eval_cases=min_eval_cases,
        )

        orchestrator = AgentFactoryOrchestrator(config=config, run_id=clean_id)

        # Background worker
        async def _worker():
            try:
                logger.info(f"Starting factory run worker for {clean_id}")
                manifest = await orchestrator.run()
                self.active_runs[clean_id]["status"] = "completed"
                self.active_runs[clean_id]["manifest"] = manifest
                status_payload["status"] = "completed"
            except Exception as e:
                logger.error(f"Factory run failed for {clean_id}: {e}", exc_info=True)
                self.active_runs[clean_id]["status"] = "failed"
                self.active_runs[clean_id]["error"] = str(e)
                status_payload["status"] = "failed"
                status_payload["error"] = str(e)
            finally:
                try:
                    with open(run_dir / "run_status.json", "w", encoding="utf-8") as f:
                        json.dump(status_payload, f, indent=2)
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
            current_stage="INGESTION",
            stage_index=0,
            total_stages=9,
            stages=[],
        )


# Global singleton manager instance
execution_manager = RunExecutionManager()
