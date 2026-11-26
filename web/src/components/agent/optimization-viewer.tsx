"use client";

import React, { useState } from "react";
import { GitCompare, RotateCcw, CheckCircle2, XCircle, Copy, Check, Download } from "lucide-react";

interface OptimizationViewerProps {
  optimizationData: any;
  runId: string;
}

export function OptimizationViewer({ optimizationData, runId }: OptimizationViewerProps) {
  const [copiedPatchId, setCopiedPatchId] = useState<string | null>(null);

  if (!optimizationData) {
    return (
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-8 text-center text-[#A1A1B5]">
        <p className="text-sm">No optimization history loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const scorecards: any[] = optimizationData.scorecards || [];
  const accepted: any[] = optimizationData.accepted_patches || [];
  const rejected: any[] = optimizationData.rejected_patches || [];
  const allPatches = [
    ...accepted.map((p) => ({ ...p, _outcome: "ACCEPTED" })),
    ...rejected.map((p) => ({ ...p, _outcome: "ROLLED BACK" })),
  ];

  const handleCopyDiff = (patchId: string, diffText: string) => {
    navigator.clipboard.writeText(diffText);
    setCopiedPatchId(patchId);
    setTimeout(() => setCopiedPatchId(null), 2000);
  };

  const handleDownloadOptimization = () => {
    const blob = new Blob([JSON.stringify(optimizationData, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${runId}_optimization_history.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#30313B] pb-4">
        <div>
          <h2 className="font-display text-lg font-semibold text-[#F5F5F7] flex items-center space-x-2">
            <GitCompare className="h-5 w-5 text-[#C5C0FF]" />
            <span>Closed-Loop Optimization & Patch Diffs</span>
          </h2>
          <p className="text-xs text-[#A1A1B5] mt-0.5">
            Max 3 bounded iterations, automatic regression rollback, and diff provenance for &apos;{runId}&apos;.
          </p>
        </div>

        <button
          type="button"
          onClick={handleDownloadOptimization}
          className="inline-flex items-center space-x-1.5 rounded-lg bg-[#5940FF] hover:bg-[#8270FF] px-3.5 py-2 text-xs font-semibold text-[#F5F5F7] transition-colors"
        >
          <Download className="h-3.5 w-3.5" />
          <span>Export Optimization JSON</span>
        </button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
          <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">Baseline Rate</span>
          <div className="mt-1 text-2xl font-semibold text-[#F5F5F7]">
            {optimizationData.baseline_pass_rate != null
              ? `${(optimizationData.baseline_pass_rate * 100).toFixed(1)}%`
              : "N/A"}
          </div>
        </div>
        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
          <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">Best Dev Rate</span>
          <div className="mt-1 text-2xl font-semibold text-[#10B981]">
            {optimizationData.best_pass_rate != null
              ? `${(optimizationData.best_pass_rate * 100).toFixed(1)}%`
              : "N/A"}
          </div>
        </div>
        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
          <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">Iterations</span>
          <div className="mt-1 text-2xl font-semibold text-[#F5F5F7]">
            {optimizationData.iterations_completed ?? 0} / 3
          </div>
        </div>
        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
          <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">Stopping Reason</span>
          <div className="mt-1 font-mono text-xs text-[#C5C0FF] break-all">
            {optimizationData.stopping_reason || "N/A"}
          </div>
        </div>
      </div>

      {/* Iteration Scorecards */}
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-3">
        <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#A1A1B5]">
          Iteration Scorecards ({scorecards.length})
        </h3>
        <div className="space-y-2.5">
          {scorecards.map((sc, idx) => {
            const devEval = sc.dev_eval_result || sc;
            const status = String(sc.status || "unknown").toLowerCase();
            const isRejected = status === "rejected";
            return (
              <div
                key={idx}
                className={`rounded-lg border p-3.5 flex flex-wrap items-center justify-between gap-3 ${
                  isRejected
                    ? "border-[#EF4444]/40 bg-[#EF4444]/5"
                    : "border-[#30313B] bg-[#131318]"
                }`}
              >
                <div className="flex items-center space-x-3">
                  <span className="font-mono text-xs font-semibold text-[#F5F5F7]">
                    Iter {sc.iteration_index ?? idx}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold uppercase border ${
                      isRejected
                        ? "border-[#EF4444]/40 bg-[#EF4444]/10 text-[#EF4444]"
                        : status === "accepted"
                        ? "border-[#10B981]/40 bg-[#10B981]/10 text-[#10B981]"
                        : "border-[#30313B] bg-[#202128] text-[#C5C0FF]"
                    }`}
                  >
                    {status}
                  </span>
                </div>

                <div className="flex items-center space-x-4 font-mono text-xs">
                  <span className="text-[#F5F5F7]">
                    Pass Rate:{" "}
                    {devEval.pass_rate != null ? `${(devEval.pass_rate * 100).toFixed(1)}%` : "N/A"}
                  </span>
                  <span className="text-[#10B981]">{devEval.passed_cases ?? 0} passed</span>
                  <span className="text-[#EF4444]">{devEval.failed_cases ?? 0} failed</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Candidate Patches & Unified Diffs */}
      <div className="space-y-4">
        <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#A1A1B5]">
          Candidate Patches & Diffs ({allPatches.length})
        </h3>
        {allPatches.length === 0 ? (
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 text-xs text-[#A1A1B5]">
            No candidate patches were modified during optimization.
          </div>
        ) : (
          allPatches.map((patch, idx) => {
            const isAccepted = patch._outcome === "ACCEPTED";
            const pid = patch.patch_id || `patch_${idx}`;
            const diffText = patch.diff || "";
            return (
              <div
                key={pid}
                className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center space-x-2">
                    {isAccepted ? (
                      <CheckCircle2 className="h-4 w-4 text-[#10B981]" />
                    ) : (
                      <RotateCcw className="h-4 w-4 text-[#EF4444]" />
                    )}
                    <span className="font-mono text-xs font-semibold text-[#F5F5F7]">{pid}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 font-mono text-[10px] border ${
                        isAccepted
                          ? "border-[#10B981]/30 bg-[#10B981]/10 text-[#10B981]"
                          : "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#EF4444]"
                      }`}
                    >
                      {patch._outcome}
                    </span>
                  </div>

                  {diffText && (
                    <button
                      type="button"
                      onClick={() => handleCopyDiff(pid, diffText)}
                      className="inline-flex items-center space-x-1 rounded-lg border border-[#30313B] bg-[#191A20] px-2.5 py-1 text-xs text-[#F5F5F7] hover:border-[#8270FF]"
                    >
                      {copiedPatchId === pid ? (
                        <Check className="h-3.5 w-3.5 text-[#10B981]" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" />
                      )}
                      <span>{copiedPatchId === pid ? "Copied Diff" : "Copy Diff"}</span>
                    </button>
                  )}
                </div>

                {patch.justification && (
                  <p className="text-xs text-[#A1A1B5]">{patch.justification}</p>
                )}

                {diffText && (
                  <pre className="rounded-lg border border-[#30313B] bg-[#131318] p-3.5 font-mono text-[11px] text-[#E4E1E9] overflow-x-auto max-h-64 whitespace-pre-wrap">
                    {diffText}
                  </pre>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
