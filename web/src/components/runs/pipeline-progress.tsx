"use client";

import React from "react";
import { CheckCircle2, Clock, AlertCircle, RotateCw, Cpu, Square } from "lucide-react";
import { RunStatus } from "@/lib/api";

interface PipelineProgressProps {
  status: RunStatus | null;
  onResume: () => void;
  isResuming: boolean;
  onCancel?: () => void;
  isCancelling?: boolean;
  actionError?: string | null;
}

const STAGE_CONFIG = [
  { key: "INGESTION", label: "1. Document Ingestion", desc: "Chunking, metadata tagging & BM25 indexing" },
  { key: "INTAKE_SYNTHESIS", label: "2. Intake Synthesis", desc: "Corpus inspection & structured requirements" },
  { key: "GROUNDABILITY", label: "3. Groundability", desc: "Evidence retrieval & 3-way feasibility breakdown" },
  { key: "AGENT_SYNTHESIS", label: "4. Agent Synthesis", desc: "Declarative JSON, prompt & tool registry" },
  { key: "EVAL_DATASET_GENERATION", label: "5. Eval Generation", desc: "Auto-generating >=20 evidence-backed cases" },
  { key: "BASELINE_EVALUATION", label: "6. Baseline Evaluation", desc: "Executing dev partition & hybrid judging" },
  { key: "CRITIC_OPTIMIZATION", label: "7. Closed-Loop Optimizer", desc: "Failure classification & targeted patching" },
  { key: "HELD_OUT_VALIDATION", label: "8. Held-Out Validation", desc: "Frozen partition verification" },
  { key: "REPORTING", label: "9. Quality Reporting", desc: "Scorecards & candid disclosure report" },
];

export function PipelineProgress({
  status,
  onResume,
  isResuming,
  onCancel,
  isCancelling = false,
  actionError = null,
}: PipelineProgressProps) {
  if (!status) {
    return (
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-8 text-center text-[#A1A1B5]">
        <Clock className="mx-auto h-8 w-8 text-[#A1A1B5] mb-2 animate-pulse" />
        <p className="text-sm font-semibold text-[#F5F5F7]">Loading Pipeline Telemetry...</p>
      </div>
    );
  }

  const isCompleted = status.status === "completed";
  const isResumableFailure =
    status.status === "failed" ||
    status.status === "cancelled" ||
    status.status === "interrupted";
  const canResume =
    isResumableFailure &&
    (status.can_resume !== undefined ? status.can_resume : status.stage_index > 0);
  const isRunning = status.status === "running";

  return (
    <div className="space-y-6">
      {/* Header Telemetry Card */}
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-base font-semibold text-[#F5F5F7] font-mono">{status.run_id}</h2>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider border ${
                isCompleted
                  ? "bg-[#10B981]/10 text-[#10B981] border-[#10B981]/30"
                  : isResumableFailure
                  ? "bg-[#EF4444]/10 text-[#EF4444] border-[#EF4444]/30"
                  : "bg-[#5940FF]/15 text-[#C5C0FF] border-[#5940FF]/40 animate-pulse"
              }`}
            >
              {status.status}
            </span>
          </div>
          <p className="text-xs text-[#A1A1B5]">
            Current Stage: <span className="font-semibold text-[#F5F5F7]">{status.current_stage}</span>{" "}
            ({status.stage_index} of {status.total_stages})
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {isRunning && onCancel && (
            <button
              type="button"
              onClick={onCancel}
              disabled={isCancelling}
              className="flex items-center space-x-1.5 rounded-lg border border-[#EF4444]/50 bg-[#EF4444]/10 hover:bg-[#EF4444]/20 px-3.5 py-2 text-xs font-semibold text-[#EF4444] disabled:opacity-50 transition-colors"
            >
              <Square className="h-3.5 w-3.5" />
              <span>{isCancelling ? "Cancelling..." : "Cancel Run"}</span>
            </button>
          )}

          {canResume && (
            <button
              type="button"
              onClick={onResume}
              disabled={isResuming}
              className="flex items-center space-x-1.5 rounded-lg bg-[#5940FF] hover:bg-[#8270FF] px-3.5 py-2 text-xs font-semibold text-[#F5F5F7] disabled:opacity-50 transition-colors"
            >
              <RotateCw className={`h-3.5 w-3.5 ${isResuming ? "animate-spin" : ""}`} />
              <span>{isResuming ? "Resuming Run..." : "Resume From Checkpoint"}</span>
            </button>
          )}

          {isResumableFailure && !canResume && (
            <span className="rounded-lg border border-[#30313B] bg-[#191A20] px-3 py-1.5 font-mono text-[11px] text-[#A1A1B5]">
              No checkpoints saved (pre-stage failure)
            </span>
          )}

          {isCompleted && (
            <div className="flex items-center space-x-2 text-xs font-medium text-[#10B981] bg-[#10B981]/10 border border-[#10B981]/30 px-3 py-1.5 rounded-lg">
              <CheckCircle2 className="h-4 w-4" />
              <span>All 9 Stages Verified</span>
            </div>
          )}
        </div>
      </div>

      {/* Real Provider & Token Telemetry Strip */}
      {(status.provider || status.execution_mode || status.llm_calls_count != null) && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-3.5">
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5] block">Execution Mode</span>
            <span className="text-xs font-semibold text-[#F5F5F7] mt-1 inline-flex items-center space-x-1.5">
              <Cpu className="h-3.5 w-3.5 text-[#C5C0FF]" />
              <span>{status.execution_mode || "model_assisted"}</span>
            </span>
          </div>
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-3.5">
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5] block">Provider / Model</span>
            <span className="font-mono text-xs text-[#C5C0FF] mt-1 block truncate">
              {status.provider || "N/A"} · {status.model_name || "N/A"}
            </span>
          </div>
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-3.5">
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5] block">LLM Calls / Latency</span>
            <span className="font-mono text-xs text-[#F5F5F7] mt-1 block">
              {status.llm_calls_count ?? 0} calls ·{" "}
              {status.llm_latency_ms != null ? `${(status.llm_latency_ms / 1000).toFixed(1)}s` : "0s"}
            </span>
          </div>
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-3.5">
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5] block">Tokens / Retries</span>
            <span className="font-mono text-xs text-[#F5F5F7] mt-1 block">
              {(status.token_usage?.prompt_tokens ?? 0) + (status.token_usage?.completion_tokens ?? 0)} tok ·{" "}
              {status.retry_count ?? 0} retries
            </span>
          </div>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-4 text-xs text-[#ffb4ab] flex items-start space-x-2.5"
        >
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-[#EF4444]" />
          <div>
            <span className="font-semibold">Action Failed:</span>
            <p className="mt-0.5 font-mono text-[11px]">{actionError}</p>
          </div>
        </div>
      )}

      {status.error && (
        <div
          role="alert"
          className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-4 text-xs text-[#ffb4ab] flex items-start space-x-2.5"
        >
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-[#EF4444]" />
          <div>
            <span className="font-semibold">Pipeline Error:</span>
            <p className="mt-0.5 font-mono text-[11px]">{status.error}</p>
          </div>
        </div>
      )}

      {/* Stepper Timeline */}
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5">
        <h3 className="font-mono text-[11px] font-medium uppercase tracking-wider text-[#A1A1B5] mb-4">
          Lifecycle Execution Stepper
        </h3>

        <div className="space-y-3">
          {STAGE_CONFIG.map((cfg, idx) => {
            const stageIndex = idx + 1;
            const stageTelemetry = status.stages?.find(
              (s) => s.stage?.toUpperCase() === cfg.key || s.stage_index === stageIndex
            );

            const isPast = stageIndex <= status.stage_index || isCompleted;
            const isCurrent = stageIndex === status.stage_index + 1 && isRunning;
            const isStageFailed = isResumableFailure && stageIndex === status.stage_index + 1;

            return (
              <div
                key={cfg.key}
                className={`flex items-start space-x-4 rounded-lg p-3.5 border transition-colors ${
                  isCurrent
                    ? "border-[#5940FF]/60 bg-[#5940FF]/10"
                    : isPast
                    ? "border-[#30313B] bg-[#131318]"
                    : "border-[#30313B]/50 bg-[#131318]/40 opacity-65"
                }`}
              >
                <div className="mt-0.5 shrink-0">
                  {isPast ? (
                    <div className="flex h-6 w-6 items-center justify-center rounded-full bg-[#10B981]/15 text-[#10B981] border border-[#10B981]/30">
                      <CheckCircle2 className="h-4 w-4" />
                    </div>
                  ) : isCurrent ? (
                    <div className="flex h-6 w-6 items-center justify-center rounded-full bg-[#5940FF]/20 text-[#C5C0FF] border border-[#5940FF]/40 animate-pulse">
                      <Clock className="h-3.5 w-3.5" />
                    </div>
                  ) : isStageFailed ? (
                    <div className="flex h-6 w-6 items-center justify-center rounded-full bg-[#EF4444]/15 text-[#EF4444] border border-[#EF4444]/30">
                      <AlertCircle className="h-4 w-4" />
                    </div>
                  ) : (
                    <div className="flex h-6 w-6 items-center justify-center rounded-full bg-[#191A20] text-[#A1A1B5] border border-[#30313B] text-xs font-mono">
                      {stageIndex}
                    </div>
                  )}
                </div>

                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`text-xs font-semibold ${
                        isPast ? "text-[#F5F5F7]" : isCurrent ? "text-[#C5C0FF]" : "text-[#A1A1B5]"
                      }`}
                    >
                      {cfg.label}
                    </span>
                    {stageTelemetry && stageTelemetry.duration_ms ? (
                      <span className="font-mono text-[11px] text-[#A1A1B5]">
                        {(stageTelemetry.duration_ms / 1000).toFixed(2)}s
                      </span>
                    ) : null}
                  </div>
                  <p className="text-[11px] text-[#A1A1B5] mt-0.5">{cfg.desc}</p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
