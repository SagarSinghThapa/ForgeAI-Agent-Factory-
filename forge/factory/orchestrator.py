"""AgentFactoryOrchestrator executing the complete 17-stage autonomous agent generation pipeline."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
from typing import Any, Dict, List, Optional
import uuid

from forge.core.llm.base import BaseLLMClient
from forge.core.logging import get_logger
from forge.core.security.path_guard import resolve_safe_path
from forge.evaluator.generator import EvaluationGenerator
from forge.evaluator.harness import EvaluationHarness
from forge.evaluator.models import EvalDataset
from forge.factory.models import (
    ArtifactManifestItem,
    FactoryConfig,
    FactoryRunManifest,
    FactoryStage,
    StageTelemetry,
)
from forge.factory.recovery import RecoveryManager, StageCheckpoint
from forge.generator.generator import DeclarativeAgentGenerator
from forge.generator.models import AgentDefinition
from forge.guard.checker import GroundabilityGuard
from forge.guard.models import GroundabilityReport
from forge.ingestion.indexer import BM25Index
from forge.ingestion.pipeline import DocumentIngestionPipeline
from forge.intake.interviewer import IntakeInterviewer
from forge.intake.models import ClarificationAnswer, StructuredRequirements
from forge.judge.hybrid import HybridJudge
from forge.judge.semantic import SemanticJudge
from forge.optimizer.loop import OptimizationLoop, OptimizationResult
from forge.reporter.reporter import HonestReporter
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.current_date import CurrentDateTool

logger = get_logger("forge.factory.orchestrator")


class AgentFactoryOrchestrator:
    """Headless, domain-agnostic factory orchestrator transforming unseen briefs & docs into validated agents."""

    def __init__(
        self,
        config: FactoryConfig,
        llm_client: Optional[BaseLLMClient] = None,
        run_id: Optional[str] = None,
    ):
        self.config = config
        self.llm_client = llm_client
        self.run_id = run_id or f"run_{uuid.uuid4().hex[:8]}"
        self.output_dir = Path(config.output_dir)
        self.recovery = RecoveryManager(self.output_dir)

        # Pipeline state containers
        self.chunks: list = []
        self.index: Optional[BM25Index] = None
        self.requirements: Optional[StructuredRequirements] = None
        self.groundability_report: Optional[GroundabilityReport] = None
        self.initial_agent: Optional[AgentDefinition] = None
        self.best_agent: Optional[AgentDefinition] = None
        self.eval_dataset: Optional[EvalDataset] = None
        self.opt_result: Optional[OptimizationResult] = None
        self.stage_telemetries: List[StageTelemetry] = []

    async def run(self) -> FactoryRunManifest:
        """Execute all pipeline stages unattended with stage-by-stage checkpointing."""
        pipeline_start = time.perf_counter()
        self.recovery.acquire_lock(self.run_id)

        try:
            self._setup_directories()

            # Stage 1: Document Ingestion & Archival Provenance
            await self._run_stage_ingestion()

            # Stage 2: Intake Interview & Requirements Synthesis (Unattended Mode)
            await self._run_stage_intake()

            # Stage 3: Groundability Assessment & Scope Screening
            await self._run_stage_groundability()

            # Stage 4: Declarative Agent Synthesis
            await self._run_stage_agent_synthesis()

            # Stage 5: Evaluation Dataset Generation & Freezing
            await self._run_stage_eval_generation()

            # Stage 6 & 7: Critic-Optimization Loop
            await self._run_stage_optimization()

            # Stage 8: Post-Hoc Held-Out Evaluation
            held_out_run = await self._run_stage_held_out()

            # Stage 9: Honest Quality Reporting
            report = await self._run_stage_reporting(held_out_run)

            # Stage 10: Packaging, Artifact Manifest & Runnable Bundle
            manifest = await self._run_stage_packaging(report, pipeline_start)

            return manifest

        except Exception as exc:
            logger.error(f"Factory pipeline execution failed: {exc}")
            raise
        finally:
            self.recovery.release_lock()

    async def resume(self) -> FactoryRunManifest:
        """Resume pipeline from the latest completed stage checkpoint."""
        pipeline_start = time.perf_counter()
        latest_cp = self.recovery.load_latest_checkpoint()
        if not latest_cp:
            logger.info("No existing checkpoints found. Running full pipeline from start.")
            return await self.run()

        self.run_id = latest_cp.run_id
        self.recovery.acquire_lock(self.run_id)

        try:
            self._setup_directories()
            logger.info(f"Resuming pipeline from stage {latest_cp.stage_index} ({latest_cp.stage.value})")

            # Restore state up to latest checkpoint
            self._restore_from_checkpoints()

            # Continue executing remaining stages
            if latest_cp.stage_index < 1:
                await self._run_stage_ingestion()
            if latest_cp.stage_index < 2:
                await self._run_stage_intake()
            if latest_cp.stage_index < 3:
                await self._run_stage_groundability()
            if latest_cp.stage_index < 4:
                await self._run_stage_agent_synthesis()
            if latest_cp.stage_index < 5:
                await self._run_stage_eval_generation()
            if latest_cp.stage_index < 7:
                await self._run_stage_optimization()

            held_out_run = await self._run_stage_held_out()
            report = await self._run_stage_reporting(held_out_run)
            manifest = await self._run_stage_packaging(report, pipeline_start)
            return manifest

        finally:
            self.recovery.release_lock()

    # --- STAGE IMPLEMENTATIONS ---

    async def _run_stage_ingestion(self) -> None:
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()

        src_dir_raw = Path(self.config.documents_dir)
        if not src_dir_raw.exists() or not src_dir_raw.is_dir():
            raise FileNotFoundError(f"Source documents directory does not exist: {src_dir_raw}")

        src_dir = src_dir_raw.resolve(strict=True)
        doc_dest = resolve_safe_path("documents", allowed_root=self.output_dir)
        doc_dest.mkdir(parents=True, exist_ok=True)

        # Stage documents idempotently: skip same-file sources and never silently overwrite differing files
        for item in sorted(src_dir.iterdir(), key=lambda p: p.name):
            # Enforce symlink / path traversal safety before touching file contents
            safe_src = resolve_safe_path(item.name, allowed_root=src_dir)
            if not safe_src.is_file():
                continue

            safe_dst = resolve_safe_path(item.name, allowed_root=doc_dest)
            if self._is_same_file(safe_src, safe_dst):
                logger.debug(f"Document already staged at destination, skipping copy: {safe_dst.name}")
                continue

            if safe_dst.exists():
                if self._sha256_file(safe_src) == self._sha256_file(safe_dst):
                    logger.debug(f"Identical document already present at destination, skipping copy: {safe_dst.name}")
                    continue
                raise FileExistsError(
                    f"Destination document '{safe_dst}' already exists with different content; refusing to overwrite."
                )

            shutil.copy2(safe_src, safe_dst)

        pipeline = DocumentIngestionPipeline(base_dir=doc_dest)
        ingestion = pipeline.ingest_directory(doc_dest)
        self.chunks = ingestion.chunks

        if not self.chunks or ingestion.total_docs == 0:
            skipped_summary = "; ".join(ingestion.skipped_files[:5]) if ingestion.skipped_files else "none"
            errors_summary = (
                "; ".join(f"{e.get('file', '?')}: {e.get('error', '?')}" for e in ingestion.errors[:5])
                if ingestion.errors
                else "none"
            )
            raise ValueError(
                "Document ingestion produced 0 indexed chunks; refusing to advance with an empty corpus "
                f"(docs={ingestion.total_docs}, skipped=[{skipped_summary}], errors=[{errors_summary}])."
            )

        self.index = BM25Index()
        self.index.add_chunks(self.chunks)

        # Save index and manifest
        index_path = self.output_dir / "runnable_agent" / "index.json"
        index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index.save(index_path)

        ingestion_manifest_path = self.output_dir / "ingestion_manifest.json"
        ingestion_manifest_path.write_text(ingestion.model_dump_json(indent=2), encoding="utf-8")

        duration = (time.perf_counter() - start) * 1000
        telemetry = StageTelemetry(
            stage=FactoryStage.INGESTION,
            stage_index=1,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={"chunks_count": len(self.chunks), "files_parsed": len(ingestion.documents)},
        )
        self.stage_telemetries.append(telemetry)
        self.recovery.save_stage_checkpoint(
            StageCheckpoint(
                run_id=self.run_id,
                stage_index=1,
                stage=FactoryStage.INGESTION,
                telemetry=telemetry,
                state_data={"index_path": str(index_path), "chunks_count": len(self.chunks)},
            )
        )

    async def _run_stage_intake(self) -> None:
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()
        llm_before = self._snapshot_llm_telemetry()

        interviewer = IntakeInterviewer(llm_client=self.llm_client)

        doc_filenames = sorted({c.metadata.source_filename for c in self.chunks}) if self.chunks else []
        docs_summary = (
            f"{len(doc_filenames)} uploaded documents ({len(self.chunks)} chunks): {', '.join(doc_filenames)}"
            if doc_filenames
            else "Uploaded Documents"
        )

        # Apply interactive clarification answers from UI if supplied; otherwise run unattended intake
        answers: List[ClarificationAnswer] = []
        if self.config.clarification_answers:
            raw_items = self.config.clarification_answers
            if all(isinstance(item, dict) and "question" in item and "answer" in item for item in raw_items):
                answers = [ClarificationAnswer(**item) for item in raw_items]
            else:
                answer_map = {
                    str(item.get("question_id")): str(item.get("answer", ""))
                    for item in raw_items
                    if isinstance(item, dict) and item.get("question_id")
                }
                answers = await interviewer.conduct_interview_async(
                    brief=self.config.brief,
                    documents_summary=docs_summary,
                    interactive=False,
                    user_answers=answer_map,
                )
        else:
            answers = await interviewer.conduct_interview_async(
                brief=self.config.brief,
                documents_summary=docs_summary,
                interactive=not self.config.unattended,
            )

        self.requirements = await interviewer.synthesize_requirements_async(
            brief=self.config.brief,
            documents_summary=docs_summary,
            answers=answers,
        )

        req_path = self.output_dir / "requirements.json"
        req_path.write_text(self.requirements.model_dump_json(indent=2), encoding="utf-8")

        intake_path = self.output_dir / "intake_clarifications.json"
        intake_path.write_text(json.dumps([a.model_dump() for a in answers], indent=2), encoding="utf-8")

        duration = (time.perf_counter() - start) * 1000
        llm_delta = self._compute_telemetry_delta(llm_before)
        telemetry = StageTelemetry(
            stage=FactoryStage.INTAKE,
            stage_index=2,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={"must_answer_topics": len(self.requirements.must_answer_topics), **llm_delta},
        )
        self.stage_telemetries.append(telemetry)
        self.recovery.save_stage_checkpoint(
            StageCheckpoint(
                run_id=self.run_id,
                stage_index=2,
                stage=FactoryStage.INTAKE,
                telemetry=telemetry,
                state_data={"requirements_path": str(req_path)},
            )
        )

    async def _run_stage_groundability(self) -> None:
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()
        llm_before = self._snapshot_llm_telemetry()

        guard = GroundabilityGuard(index=self.index, llm_client=self.llm_client)
        self.groundability_report = await guard.evaluate_requirements_async(self.requirements)

        guard_path = self.output_dir / "groundability_report.json"
        guard_path.write_text(self.groundability_report.model_dump_json(indent=2), encoding="utf-8")

        duration = (time.perf_counter() - start) * 1000
        llm_delta = self._compute_telemetry_delta(llm_before)
        telemetry = StageTelemetry(
            stage=FactoryStage.GROUNDABILITY,
            stage_index=3,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={
                "supported_count": self.groundability_report.supported_count,
                "unsupported_count": self.groundability_report.unsupported_count,
                **llm_delta,
            },
        )
        self.stage_telemetries.append(telemetry)
        self.recovery.save_stage_checkpoint(
            StageCheckpoint(
                run_id=self.run_id,
                stage_index=3,
                stage=FactoryStage.GROUNDABILITY,
                telemetry=telemetry,
                state_data={"groundability_path": str(guard_path)},
            )
        )

    async def _run_stage_agent_synthesis(self) -> None:
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()

        corpus_file_types = {c.metadata.doc_type for c in self.chunks}
        gateway = self._build_gateway()

        self.initial_agent = DeclarativeAgentGenerator.generate(
            requirements=self.requirements,
            groundability_report=self.groundability_report,
            corpus_file_types=corpus_file_types,
        )
        self.initial_agent.llm_config.provider = self.config.model_provider
        self.initial_agent.llm_config.model = self.config.model_name

        init_agent_path = self.output_dir / "agent_definition_initial.json"
        self.initial_agent.save(init_agent_path)

        duration = (time.perf_counter() - start) * 1000
        telemetry = StageTelemetry(
            stage=FactoryStage.AGENT_SYNTHESIS,
            stage_index=4,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={"tools_attached": [t.tool_name for t in self.initial_agent.tools]},
        )
        self.stage_telemetries.append(telemetry)
        self.recovery.save_stage_checkpoint(
            StageCheckpoint(
                run_id=self.run_id,
                stage_index=4,
                stage=FactoryStage.AGENT_SYNTHESIS,
                telemetry=telemetry,
                state_data={"initial_agent_path": str(init_agent_path)},
            )
        )

    async def _run_stage_eval_generation(self) -> None:
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()

        eval_gen = EvaluationGenerator(
            index=self.index,
            chunks=self.chunks,
            requirements=self.requirements,
            target_count=self.config.min_eval_cases,
        )
        self.eval_dataset = eval_gen.generate_dataset()

        eval_dataset_path = self.output_dir / "evaluation_dataset.json"
        self.eval_dataset.save(eval_dataset_path)

        # Save prompts and rejection log
        prompts_path = self.output_dir / "evaluation_prompts.json"
        prompts_path.write_text(json.dumps(self.eval_dataset.generation_prompt_log, indent=2), encoding="utf-8")

        rejection_path = self.output_dir / "rejection_log.json"
        rejection_path.write_text(
            json.dumps([r.model_dump() for r in self.eval_dataset.rejection_log], indent=2), encoding="utf-8"
        )

        duration = (time.perf_counter() - start) * 1000
        telemetry = StageTelemetry(
            stage=FactoryStage.EVAL_GENERATION,
            stage_index=5,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={
                "dev_cases": len(self.eval_dataset.cases),
                "held_out_cases": len(self.eval_dataset.held_out_cases),
                "total_cases": len(self.eval_dataset.cases) + len(self.eval_dataset.held_out_cases),
            },
        )
        self.stage_telemetries.append(telemetry)
        self.recovery.save_stage_checkpoint(
            StageCheckpoint(
                run_id=self.run_id,
                stage_index=5,
                stage=FactoryStage.EVAL_GENERATION,
                telemetry=telemetry,
                state_data={"eval_dataset_path": str(eval_dataset_path)},
            )
        )

    async def _run_stage_optimization(self) -> None:
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()
        llm_before = self._snapshot_llm_telemetry()

        retriever = HybridRetriever(index=self.index)
        gateway = self._build_gateway()
        sem_judge = SemanticJudge(llm_client=self.llm_client) if self.llm_client else None
        judge = HybridJudge(semantic_judge=sem_judge)
        allowed_tools = [t.tool_name for t in self.initial_agent.tools]

        def make_harness(agent_def: AgentDefinition) -> EvaluationHarness:
            runner = AgentRunner(
                agent_def=agent_def,
                retriever=retriever,
                gateway=gateway,
                llm_client=self.llm_client,
                raise_on_llm_error=(self.llm_client is not None),
            )
            return EvaluationHarness(runner=runner, judge=judge, allowed_tools=allowed_tools)

        opt_checkpoint_dir = self.output_dir / "optimizations"
        opt_checkpoint_dir.mkdir(parents=True, exist_ok=True)

        loop = OptimizationLoop(
            harness_factory=make_harness,
            max_iterations=self.config.max_iterations,
            checkpoint_dir=opt_checkpoint_dir,
        )

        self.opt_result = await loop.run(self.initial_agent, self.eval_dataset)
        self.best_agent = self.opt_result.best_agent

        # Save final locked agent definition
        final_agent_path = self.output_dir / "agent_definition_final.json"
        self.best_agent.save(final_agent_path)

        # Save optimization history
        opt_history_path = self.output_dir / "optimization_history.json"
        opt_history_data = {
            "baseline_pass_rate": self.opt_result.baseline_pass_rate,
            "best_pass_rate": self.opt_result.best_pass_rate,
            "iterations_completed": self.opt_result.iterations_completed,
            "stopping_reason": self.opt_result.stopping_reason,
            "accepted_patches": [p.model_dump() for p in self.opt_result.accepted_patches],
            "rejected_patches": [p.model_dump() for p in self.opt_result.rejected_patches],
            "scorecards": [cp.model_dump() for cp in self.opt_result.history],
        }
        opt_history_path.write_text(json.dumps(opt_history_data, indent=2), encoding="utf-8")

        # Save baseline/dev evaluation result
        dev_eval_path = self.output_dir / "dev_evaluation_result.json"
        if self.opt_result.history:
            dev_eval_path.write_text(self.opt_result.history[-1].eval_summary.model_dump_json(indent=2), encoding="utf-8")

        duration = (time.perf_counter() - start) * 1000
        llm_delta = self._compute_telemetry_delta(llm_before)
        telemetry = StageTelemetry(
            stage=FactoryStage.CRITIC_OPTIMIZATION,
            stage_index=7,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={
                "baseline_pass_rate": self.opt_result.baseline_pass_rate,
                "best_pass_rate": self.opt_result.best_pass_rate,
                "iterations_completed": self.opt_result.iterations_completed,
                **llm_delta,
            },
        )
        self.stage_telemetries.append(telemetry)
        self.recovery.save_stage_checkpoint(
            StageCheckpoint(
                run_id=self.run_id,
                stage_index=7,
                stage=FactoryStage.CRITIC_OPTIMIZATION,
                telemetry=telemetry,
                state_data={"final_agent_path": str(final_agent_path)},
            )
        )

    async def _run_stage_held_out(self):
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()
        llm_before = self._snapshot_llm_telemetry()

        retriever = HybridRetriever(index=self.index)
        gateway = self._build_gateway()
        sem_judge = SemanticJudge(llm_client=self.llm_client) if self.llm_client else None
        judge = HybridJudge(semantic_judge=sem_judge)
        allowed_tools = [t.tool_name for t in self.best_agent.tools]

        best_runner = AgentRunner(
            agent_def=self.best_agent,
            retriever=retriever,
            gateway=gateway,
            llm_client=self.llm_client,
            raise_on_llm_error=(self.llm_client is not None),
        )

        reporter = HonestReporter(output_dir=self.output_dir)
        held_out_run = await reporter.evaluate_held_out(
            agent_runner=best_runner,
            judge=judge,
            dataset=self.eval_dataset,
            allowed_tools=allowed_tools,
        )

        held_out_path = self.output_dir / "held_out_evaluation_result.json"
        held_out_run.save(held_out_path)

        duration = (time.perf_counter() - start) * 1000
        llm_delta = self._compute_telemetry_delta(llm_before)
        telemetry = StageTelemetry(
            stage=FactoryStage.HELD_OUT_VALIDATION,
            stage_index=8,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={
                "held_out_cases": held_out_run.summary.total_cases,
                "held_out_pass_rate": held_out_run.summary.pass_rate,
                **llm_delta,
            },
        )
        self.stage_telemetries.append(telemetry)
        self.recovery.save_stage_checkpoint(
            StageCheckpoint(
                run_id=self.run_id,
                stage_index=8,
                stage=FactoryStage.HELD_OUT_VALIDATION,
                telemetry=telemetry,
                state_data={"held_out_path": str(held_out_path)},
            )
        )
        return held_out_run

    async def _run_stage_reporting(self, held_out_run):
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()

        reporter = HonestReporter(output_dir=self.output_dir)
        exec_telemetry = self._aggregate_run_llm_telemetry()
        report = reporter.generate_report(
            self.opt_result,
            held_out_result=held_out_run,
            execution_telemetry=exec_telemetry,
        )

        # Save both inside reports/ and root for reviewer convenience
        json_path, md_path = reporter.save_report(report)
        shutil.copy2(json_path, self.output_dir / "quality_report.json")
        shutil.copy2(md_path, self.output_dir / "quality_report.md")

        duration = (time.perf_counter() - start) * 1000
        telemetry = StageTelemetry(
            stage=FactoryStage.REPORTING,
            stage_index=9,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={"verdict": report.readiness_verdict.value},
        )
        self.stage_telemetries.append(telemetry)
        self.recovery.save_stage_checkpoint(
            StageCheckpoint(
                run_id=self.run_id,
                stage_index=9,
                stage=FactoryStage.REPORTING,
                telemetry=telemetry,
                state_data={"report_json": str(json_path), "report_md": str(md_path)},
            )
        )
        return report

    async def _run_stage_packaging(self, report, pipeline_start: float) -> FactoryRunManifest:
        start = time.perf_counter()
        st_start = datetime.now(timezone.utc).isoformat()

        # Save standalone runnable agent bundle
        runnable_dir = self.output_dir / "runnable_agent"
        runnable_dir.mkdir(parents=True, exist_ok=True)
        self.best_agent.save(runnable_dir / "agent_definition.json")
        self.index.save(runnable_dir / "index.json")

        # Copy original brief and synthetic prompts if available
        (self.output_dir / "BRIEF.md").write_text(self.config.brief, encoding="utf-8")
        synth_src = self.config.documents_dir.parent / "SYNTHESIS_PROMPT.md"
        synth_dst = self.output_dir / "SYNTHESIS_PROMPT.md"
        if synth_src.exists() and not self._is_same_file(synth_src, synth_dst) and not synth_dst.exists():
            shutil.copy2(synth_src, synth_dst)

        # Launcher script for end-users and reviewers
        runner_script = (
            "\"\"\"Standalone launcher for executing the generated agent.\"\"\"\n\n"
            "import asyncio\n"
            "from pathlib import Path\n"
            "from forge.generator.models import AgentDefinition\n"
            "from forge.ingestion.indexer import BM25Index\n"
            "from forge.retrieval.hybrid import HybridRetriever\n"
            "from forge.runner.cli import AgentChatCLI\n"
            "from forge.runner.runner import AgentRunner\n"
            "from forge.tools.gateway import MCPGateway\n"
            "from forge.tools.registry.calculator import CalculatorTool\n"
            "from forge.tools.registry.csv_lookup import CSVLookupTool\n"
            "from forge.tools.registry.current_date import CurrentDateTool\n\n"
            "async def main():\n"
            "    base_dir = Path(__file__).parent\n"
            "    agent_def = AgentDefinition.load(base_dir / 'agent_definition.json')\n"
            "    index = BM25Index.load(base_dir / 'index.json')\n"
            "    retriever = HybridRetriever(index=index)\n"
            "    gateway = MCPGateway()\n"
            "    gateway.register_tool(CalculatorTool())\n"
            "    gateway.register_tool(CSVLookupTool(allowed_root=base_dir.parent))\n"
            "    gateway.register_tool(CurrentDateTool())\n"
            "    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=gateway)\n"
            "    cli = AgentChatCLI(runner=runner)\n"
            "    await cli.start()\n\n"
            "if __name__ == '__main__':\n"
            "    asyncio.run(main())\n"
        )
        (runnable_dir / "run.py").write_text(runner_script, encoding="utf-8")
        (runnable_dir / "run.bat").write_text("@echo off\npython run.py\npause\n", encoding="utf-8")

        # Compile comprehensive artifact manifest with SHA-256 hashes
        artifacts_manifest = self._generate_artifact_manifest()

        total_pipeline_ms = (time.perf_counter() - pipeline_start) * 1000
        duration = (time.perf_counter() - start) * 1000

        telemetry = StageTelemetry(
            stage=FactoryStage.PACKAGING,
            stage_index=10,
            start_time=st_start,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration, 2),
            metrics={"total_artifacts": len(artifacts_manifest)},
        )
        self.stage_telemetries.append(telemetry)

        exec_telemetry = self._aggregate_run_llm_telemetry()
        manifest = FactoryRunManifest(
            run_id=self.run_id,
            config=self.config,
            stages=self.stage_telemetries,
            total_duration_ms=round(total_pipeline_ms, 2),
            initial_version=self.initial_agent.version,
            final_version=self.best_agent.version,
            baseline_pass_rate=self.opt_result.baseline_pass_rate,
            final_dev_pass_rate=self.opt_result.best_pass_rate,
            held_out_pass_rate=report.held_out_pass_rate,
            readiness_verdict=report.readiness_verdict.value,
            execution_mode=exec_telemetry["execution_mode"],
            provider=exec_telemetry["provider"],
            model_name=exec_telemetry["model_name"],
            llm_calls_count=exec_telemetry["llm_calls_count"],
            retry_count=exec_telemetry["retry_count"],
            llm_latency_ms=exec_telemetry["llm_latency_ms"],
            token_usage=exec_telemetry["token_usage"],
            fallback_used=exec_telemetry["fallback_used"],
            artifacts=artifacts_manifest,
            status="success",
        )

        manifest_path = self.output_dir / "manifest.json"
        manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

        return manifest

    # --- HELPERS ---

    def _snapshot_llm_telemetry(self) -> Dict[str, Any]:
        """Safely capture a BaseLLMClient telemetry snapshot before a stage runs."""
        if self.llm_client is None or not hasattr(self.llm_client, "get_telemetry"):
            return {}
        try:
            snap = self.llm_client.get_telemetry()
            return snap.model_dump() if hasattr(snap, "model_dump") else {}
        except Exception:
            return {}

    def _compute_telemetry_delta(self, before: Dict[str, Any]) -> Dict[str, Any]:
        """Compute per-stage LLM telemetry deltas without double-counting prior stages."""
        if self.llm_client is None or not hasattr(self.llm_client, "get_telemetry"):
            return {"llm_calls": 0, "retry_count": 0, "llm_latency_ms": 0.0}
        after_raw = self._snapshot_llm_telemetry()
        if not after_raw:
            return {"llm_calls": 0, "retry_count": 0, "llm_latency_ms": 0.0}

        delta: Dict[str, Any] = {
            "llm_calls": max(0, int(after_raw.get("call_count", 0)) - int(before.get("call_count", 0))),
            "retry_count": max(0, int(after_raw.get("retry_count", 0)) - int(before.get("retry_count", 0))),
            "llm_latency_ms": round(
                max(0.0, float(after_raw.get("total_latency_ms", 0.0)) - float(before.get("total_latency_ms", 0.0))),
                2,
            ),
        }
        for key in ("prompt_tokens", "completion_tokens", "reasoning_tokens"):
            a_val = after_raw.get(key)
            b_val = before.get(key)
            if a_val is not None:
                delta[key] = max(0, int(a_val) - int(b_val or 0))
            else:
                delta[key] = None
        return delta

    def _aggregate_run_llm_telemetry(self) -> Dict[str, Any]:
        """Sum per-stage telemetry across unique stage indices (resume-safe, no double-counting)."""
        by_stage: Dict[int, StageTelemetry] = {}
        for st in self.stage_telemetries:
            by_stage[st.stage_index] = st

        total_calls = 0
        total_retries = 0
        total_latency = 0.0
        token_sums: Dict[str, Optional[int]] = {
            "prompt_tokens": None,
            "completion_tokens": None,
            "reasoning_tokens": None,
        }
        for st in by_stage.values():
            m = st.metrics or {}
            total_calls += int(m.get("llm_calls", 0) or 0)
            total_retries += int(m.get("retry_count", 0) or 0)
            total_latency += float(m.get("llm_latency_ms", 0.0) or 0.0)
            for tk in token_sums:
                v = m.get(tk)
                if v is not None:
                    token_sums[tk] = (token_sums[tk] or 0) + int(v)

        snap = self._snapshot_llm_telemetry()
        provider = snap.get("provider") or (self.config.model_provider if self.llm_client else None)
        model_name = snap.get("model") or (self.config.model_name if self.llm_client else None)

        if self.llm_client is None:
            execution_mode = "deterministic_only"
        elif total_calls > 0:
            execution_mode = "model_assisted"
        else:
            execution_mode = "mixed_fallback"

        return {
            "execution_mode": execution_mode,
            "provider": provider,
            "model_name": model_name,
            "llm_calls_count": total_calls,
            "retry_count": total_retries,
            "llm_latency_ms": round(total_latency, 2),
            "token_usage": {k: v for k, v in token_sums.items() if v is not None},
            "fallback_used": execution_mode == "mixed_fallback",
        }

    @staticmethod
    def _is_same_file(src: Path, dst: Path) -> bool:
        """Return True if both paths refer to the same existing file on disk."""
        if not dst.exists():
            return False
        try:
            if os.path.samefile(src, dst):
                return True
        except OSError:
            pass
        return src.resolve(strict=False) == dst.resolve(strict=False)

    @staticmethod
    def _sha256_file(file_path: Path) -> str:
        """Compute SHA-256 digest of a file without loading unnecessary copies."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _setup_directories(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "documents").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "requirements").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "agents").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "evaluations").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "optimizations").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "reports").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "runnable_agent").mkdir(parents=True, exist_ok=True)

    def _build_gateway(self) -> MCPGateway:
        gateway = MCPGateway()
        gateway.register_tool(CSVLookupTool(allowed_root=self.output_dir))
        gateway.register_tool(CalculatorTool())
        gateway.register_tool(CurrentDateTool())
        return gateway

    def _restore_from_checkpoints(self) -> None:
        """Rehydrate memory objects from persisted checkpoint JSON files."""
        cps = self.recovery.load_all_checkpoints()
        for cp in cps:
            self.stage_telemetries.append(cp.telemetry)
            if cp.stage == FactoryStage.INGESTION:
                self.index = BM25Index.load(self.output_dir / "runnable_agent" / "index.json")
                pipeline = DocumentIngestionPipeline(base_dir=self.output_dir / "documents")
                self.chunks = pipeline.ingest_directory(self.output_dir / "documents").chunks
            elif cp.stage == FactoryStage.INTAKE:
                req_path = self.output_dir / "requirements.json"
                if req_path.exists():
                    self.requirements = StructuredRequirements.model_validate_json(req_path.read_text(encoding="utf-8"))
            elif cp.stage == FactoryStage.GROUNDABILITY:
                guard_path = self.output_dir / "groundability_report.json"
                if guard_path.exists():
                    self.groundability_report = GroundabilityReport.model_validate_json(guard_path.read_text(encoding="utf-8"))
            elif cp.stage == FactoryStage.AGENT_SYNTHESIS:
                init_agent_path = self.output_dir / "agent_definition_initial.json"
                if init_agent_path.exists():
                    self.initial_agent = AgentDefinition.load(init_agent_path)
            elif cp.stage == FactoryStage.EVAL_GENERATION:
                eval_path = self.output_dir / "evaluation_dataset.json"
                if eval_path.exists():
                    self.eval_dataset = EvalDataset.load(eval_path)
            elif cp.stage == FactoryStage.CRITIC_OPTIMIZATION:
                final_agent_path = self.output_dir / "agent_definition_final.json"
                if final_agent_path.exists():
                    self.best_agent = AgentDefinition.load(final_agent_path)

    def _generate_artifact_manifest(self) -> List[ArtifactManifestItem]:
        """Index every generated artifact with exact size and SHA-256 hash."""
        items: List[ArtifactManifestItem] = []
        for file_path in sorted(self.output_dir.rglob("*")):
            if file_path.is_file() and not file_path.name.startswith("."):
                rel_path = str(file_path.relative_to(self.output_dir)).replace("\\", "/")
                content_bytes = file_path.read_bytes()
                sha256 = hashlib.sha256(content_bytes).hexdigest()
                desc = self._describe_artifact(rel_path)
                items.append(
                    ArtifactManifestItem(
                        relative_path=rel_path,
                        absolute_path=str(file_path),
                        size_bytes=len(content_bytes),
                        sha256_hash=sha256,
                        description=desc,
                    )
                )
        return items

    def _describe_artifact(self, rel_path: str) -> str:
        if "BRIEF" in rel_path:
            return "Original input business requirements brief"
        if "SYNTHESIS_PROMPT" in rel_path:
            return "Committed generation prompt for synthetic document corpus"
        if rel_path.startswith("documents/"):
            return "Mirrored source document collection"
        if "ingestion_manifest" in rel_path:
            return "Ingested documents manifest and chunk partition telemetry"
        if "requirements" in rel_path:
            return "Validated structured requirements contract"
        if "intake_clarifications" in rel_path:
            return "Intake clarification questions and conservative assumptions"
        if "groundability_report" in rel_path:
            return "Groundability gap analysis and scope assessment report"
        if "agent_definition_initial" in rel_path:
            return "Declarative initial agent definition prior to closed-loop optimization"
        if "agent_definition_final" in rel_path:
            return "Final locked declarative agent definition after closed-loop optimization"
        if "evaluation_dataset" in rel_path:
            return "Frozen grounded evaluation test cases with expected facts and citations"
        if "evaluation_prompts" in rel_path:
            return "Captured prompt templates used for evaluation case synthesis"
        if "rejection_log" in rel_path:
            return "Audit log of rejected candidate evaluation cases and rejection reasons"
        if "dev_evaluation_result" in rel_path:
            return "Active development test suite execution results and telemetry"
        if "held_out_evaluation_result" in rel_path:
            return "Isolated held-out test suite execution results and scores"
        if "optimization_history" in rel_path:
            return "Iteration scorecards, unified diffs, and accepted/rejected patches"
        if "quality_report.json" in rel_path:
            return "Comprehensive machine-readable quality report and failure post-mortems"
        if "quality_report.md" in rel_path:
            return "Human-readable Markdown quality report with scorecards and disclosures"
        if "manifest.json" in rel_path:
            return "Master execution manifest with SHA-256 hashes and stage latencies"
        if "runnable_agent/" in rel_path:
            return "Standalone deployable agent package and execution launcher"
        return "Generated factory lifecycle artifact"
