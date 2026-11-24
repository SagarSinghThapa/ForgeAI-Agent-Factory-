"use client";

import React from "react";
import { CheckCircle2, Clock, AlertTriangle, ArrowRight, Shield, Award, FileText, HelpCircle } from "lucide-react";
import { RunSummary } from "@/lib/api";

interface RunHistoryTableProps {
  runs: RunSummary[];
  selectedRunId: string;
  onSelectRun: (runId: string) => void;
  onLaunchNew: () => void;
}

export function getVerdictBadge(verdict?: string | null) {
  const normalized = verdict ? verdict.toLowerCase().trim() : null;
  if (normalized === "ready_for_deployment") {
    return (
      <span className="inline-flex items-center space-x-1 rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-0.5 text-xs font-medium text-emerald-400">
        <CheckCircle2 className="h-3 w-3" />
        <span>Ready for Deployment</span>
      </span>
    );
  }
  if (normalized === "conditional_approval") {
    return (
      <span className="inline-flex items-center space-x-1 rounded-full bg-amber-500/15 border border-amber-500/30 px-2.5 py-0.5 text-xs font-medium text-amber-400">
        <Clock className="h-3 w-3" />
        <span>Conditional Approval</span>
      </span>
    );
  }
  if (normalized === "needs_human_review") {
    return (
      <span className="inline-flex items-center space-x-1 rounded-full bg-rose-500/15 border border-rose-500/30 px-2.5 py-0.5 text-xs font-medium text-rose-400">
        <AlertTriangle className="h-3 w-3" />
        <span>Needs Human Review</span>
      </span>
    );
  }
  return (
    <span className="inline-flex items-center space-x-1 rounded-full bg-slate-500/15 border border-slate-500/30 px-2.5 py-0.5 text-xs font-medium text-slate-400">
      <HelpCircle className="h-3 w-3" />
      <span>Unknown</span>
    </span>
  );
}

export function RunHistoryTable({
  runs,
  selectedRunId,
  onSelectRun,
  onLaunchNew,
}: RunHistoryTableProps) {

  return (
    <div className="space-y-6">
      {/* Overview Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Total Factory Runs</span>
            <Shield className="h-4 w-4 text-marine-400" />
          </div>
          <div className="mt-2 flex items-baseline space-x-2">
            <span className="text-2xl font-bold text-white">{runs.length}</span>
            <span className="text-xs text-slate-400">completed & active</span>
          </div>
        </div>

        <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Demonstration Packages</span>
            <Award className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 flex items-baseline space-x-2">
            <span className="text-2xl font-bold text-emerald-400">2 Packages</span>
            <span className="text-xs text-slate-400">HR & Maritime</span>
          </div>
        </div>

        <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Evaluation Philosophy</span>
            <FileText className="h-4 w-4 text-marine-300" />
          </div>
          <div className="mt-2">
            <span className="text-xs font-semibold text-marine-300">Strict Zero-Mock Isolation</span>
            <p className="text-[11px] text-slate-400 mt-0.5">Real LLM inference & deterministic rule judges</p>
          </div>
        </div>
      </div>

      {/* Table Section */}
      <div className="rounded-xl border border-navy-800 bg-navy-900/80 shadow-md overflow-hidden">
        <div className="flex items-center justify-between border-b border-navy-800 px-6 py-4">
          <div>
            <h3 className="font-semibold text-white text-base">Fleet Run Directory</h3>
            <p className="text-xs text-slate-400">Select any demonstration package or custom run to inspect verification traces</p>
          </div>
          <button
            onClick={onLaunchNew}
            className="rounded-lg bg-marine-500 hover:bg-marine-400 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition-all"
          >
            + Launch New Agent Run
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-navy-800 bg-navy-950/70 uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-6 py-3.5 font-semibold">Run Identifier</th>
                <th className="px-6 py-3.5 font-semibold">Requirements Brief</th>
                <th className="px-6 py-3.5 font-semibold">Development Rate</th>
                <th className="px-6 py-3.5 font-semibold">Held-Out Rate</th>
                <th className="px-6 py-3.5 font-semibold">Readiness Status</th>
                <th className="px-6 py-3.5 font-semibold">Artifacts</th>
                <th className="px-6 py-3.5 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800/60">
              {runs.map((r) => {
                const isSelected = r.run_id === selectedRunId;
                return (
                  <tr
                    key={r.run_id}
                    className={`transition-colors hover:bg-navy-800/40 ${
                      isSelected ? "bg-marine-500/10 border-l-2 border-marine-400" : ""
                    }`}
                  >
                    <td className="px-6 py-4">
                      <div className="flex items-center space-x-2">
                        {r.is_demo && (
                          <span className="rounded bg-marine-500/20 px-1.5 py-0.5 text-[10px] font-bold text-marine-300 border border-marine-500/30">
                            DEMO
                          </span>
                        )}
                        <span className="font-semibold text-white">{r.title || r.run_id}</span>
                      </div>
                      <span className="text-[11px] text-slate-400 font-mono mt-0.5 block">{r.run_id}</span>
                    </td>
                    <td className="px-6 py-4 max-w-xs truncate text-slate-300">
                      {r.brief_excerpt || "No brief excerpt available."}
                    </td>
                    <td className="px-6 py-4">
                      {r.dev_pass_rate !== null ? (
                        <div className="flex items-center space-x-2">
                          <span className="font-bold text-white text-sm">
                            {(r.dev_pass_rate * 100).toFixed(1)}%
                          </span>
                          <div className="w-16 h-1.5 rounded-full bg-navy-800 overflow-hidden">
                            <div
                              className="h-full bg-marine-400 rounded-full"
                              style={{ width: `${Math.min(100, r.dev_pass_rate * 100)}%` }}
                            />
                          </div>
                        </div>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>
                    <td className="px-6 py-4">
                      {r.held_out_pass_rate !== null ? (
                        <span className="font-semibold text-slate-200">
                          {(r.held_out_pass_rate * 100).toFixed(1)}%
                        </span>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>
                    <td className="px-6 py-4">
                      {getVerdictBadge(r.readiness_verdict)}
                    </td>
                    <td className="px-6 py-4 text-slate-300">
                      <span className="font-mono text-xs">{r.artifacts_count}</span> files
                    </td>
                    <td className="px-6 py-4 text-right">
                      <button
                        onClick={() => onSelectRun(r.run_id)}
                        className={`inline-flex items-center space-x-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-all ${
                          isSelected
                            ? "bg-marine-500 text-white shadow-sm"
                            : "border border-navy-700 bg-navy-800 text-slate-300 hover:border-marine-500 hover:text-white"
                        }`}
                      >
                        <span>{isSelected ? "Inspecting" : "Inspect"}</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
