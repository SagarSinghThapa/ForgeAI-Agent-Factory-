"use client";

import React from "react";
import { CheckCircle2, Clock, AlertCircle, PlayCircle, RotateCw } from "lucide-react";
import { RunStatus } from "@/lib/api";

interface PipelineProgressProps {
  status: RunStatus | null;
  onResume: () => void;
  isResuming: boolean;
}

const STAGE_CONFIG = [
  { key: "INGESTION", label: "1. Document Ingestion", desc: "Chunking, metadata tagging & BM25 indexing" },
  { key: "INTAKE_SYNTHESIS", label: "2. Intake Synthesis", desc: "Corpus inspection & structured requirements" },
  { key: "GROUNDABILITY", label: "3. Groundability", desc: "Evidence retrieval & 3-way feasibility breakdown" },
  { key: "AGENT_SYNTHESIS", label: "4. Agent Synthesis", desc: "Declarative JSON, prompt & tool registry" },
  { key: "EVAL_DATASET_GENERATION", label: "5. Eval Generation", desc: "Auto-generating >=20 cases across 7 categories" },
  { key: "BASELINE_EVALUATION", label: "6. Baseline Evaluation", desc: "Executing dev test partition & hybrid judging" },
  { key: "CRITIC_OPTIMIZATION", label: "7. Closed-Loop Optimizer", desc: "Failure classification & targeted prompt patching" },
  { key: "HELD_OUT_VALIDATION", label: "8. Held-Out Validation", desc: "Sequestration test verifying zero overfitting" },
  { key: "REPORTING", label: "9. Quality Reporting", desc: "Scorecard generation & honest disclosure memo" },
];

export function PipelineProgress({ status, onResume, isResuming }: PipelineProgressProps) {
  if (!status) {
    return (
      <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-8 text-center text-slate-400">
        <Clock className="mx-auto h-8 w-8 text-slate-500 mb-2 animate-pulse" />
        <p className="text-sm font-semibold">Loading Pipeline Telemetry...</p>
      </div>
    );
  }

  const isCompleted = status.status === "completed";
  const isFailed = status.status === "failed";
  const isRunning = status.status === "running";

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="rounded-xl border border-navy-800 bg-navy-900/80 p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2.5">
            <h2 className="text-base font-bold text-white font-mono">{status.run_id}</h2>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wider border ${
                isCompleted
                  ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30"
                  : isFailed
                  ? "bg-rose-500/15 text-rose-400 border-rose-500/30"
                  : "bg-marine-500/15 text-marine-400 border-marine-500/30 animate-pulse"
              }`}
            >
              {status.status}
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Current Stage: <span className="font-semibold text-slate-200">{status.current_stage}</span> ({status.stage_index} of {status.total_stages})
          </p>
        </div>

        {/* Action Controls */}
        <div className="flex items-center space-x-3">
          {isFailed && (
            <button
              onClick={onResume}
              disabled={isResuming}
              className="flex items-center space-x-1.5 rounded-lg bg-marine-500 hover:bg-marine-400 px-3.5 py-2 text-xs font-bold text-white shadow-sm disabled:opacity-50 transition-all"
            >
              <RotateCw className={`h-3.5 w-3.5 ${isResuming ? "animate-spin" : ""}`} />
              <span>{isResuming ? "Resuming Run..." : "Resume From Checkpoint"}</span>
            </button>
          )}

          {isCompleted && (
            <div className="flex items-center space-x-2 text-xs font-medium text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-3 py-1.5 rounded-lg">
              <CheckCircle2 className="h-4 w-4" />
              <span>All 9 Stages Verified</span>
            </div>
          )}
        </div>
      </div>

      {status.error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-300 flex items-start space-x-2.5">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-400" />
          <div>
            <span className="font-bold">Pipeline Error:</span>
            <p className="mt-0.5 font-mono text-[11px]">{status.error}</p>
          </div>
        </div>
      )}

      {/* Stepper Timeline */}
      <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-6 shadow-sm">
        <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-5">
          Lifecycle Execution Stepper
        </h3>

        <div className="space-y-4">
          {STAGE_CONFIG.map((cfg, idx) => {
            const stageIndex = idx + 1;
            const stageTelemetry = status.stages?.find(
              (s) => (s as any).stage === cfg.key || (s as any).stage_index === stageIndex
            );

            const isPast = stageIndex <= status.stage_index || isCompleted;
            const isCurrent = stageIndex === status.stage_index + 1 && isRunning;
            const isStageFailed = isFailed && stageIndex === status.stage_index + 1;

            return (
              <div
                key={cfg.key}
                className={`flex items-start space-x-4 rounded-lg p-3.5 border transition-all ${
                  isCurrent
                    ? "border-marine-500/50 bg-marine-500/10 shadow-sm"
                    : isPast
                    ? "border-navy-800 bg-navy-950/40"
                    : "border-navy-800/40 bg-navy-950/10 opacity-60"
                }`}
              >
                {/* Stage Icon Status */}
                <div className="mt-0.5 shrink-0">
                  {isPast ? (
                    <div className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                      <CheckCircle2 className="h-4 w-4" />
                    </div>
                  ) : isCurrent ? (
                    <div className="flex h-6 w-6 items-center justify-center rounded-full bg-marine-500/20 text-marine-400 border border-marine-500/40 animate-pulse">
                      <Clock className="h-3.5 w-3.5" />
                    </div>
                  ) : isStageFailed ? (
                    <div className="flex h-6 w-6 items-center justify-center rounded-full bg-rose-500/20 text-rose-400 border border-rose-500/30">
                      <AlertCircle className="h-4 w-4" />
                    </div>
                  ) : (
                    <div className="flex h-6 w-6 items-center justify-center rounded-full bg-navy-800 text-slate-500 border border-navy-700 text-xs font-mono">
                      {stageIndex}
                    </div>
                  )}
                </div>

                {/* Stage Description & Telemetry */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between">
                    <span className={`text-xs font-bold ${isPast ? "text-white" : isCurrent ? "text-marine-300" : "text-slate-400"}`}>
                      {cfg.label}
                    </span>
                    {stageTelemetry && (stageTelemetry as any).duration_ms ? (
                      <span className="font-mono text-[11px] text-slate-400">
                        {((stageTelemetry as any).duration_ms / 1000).toFixed(2)}s
                      </span>
                    ) : null}
                  </div>
                  <p className="text-[11px] text-slate-400 mt-0.5">{cfg.desc}</p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
