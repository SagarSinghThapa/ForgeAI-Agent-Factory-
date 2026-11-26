"use client";

import React from "react";
import {
  CheckCircle2,
  Clock,
  AlertTriangle,
  ArrowRight,
  Shield,
  Award,
  FileText,
  HelpCircle,
  MessageSquare,
} from "lucide-react";
import { RunSummary } from "@/lib/api";

interface RunHistoryTableProps {
  runs: RunSummary[];
  selectedRunId: string;
  onSelectRun: (runId: string) => void;
  onOpenPlayground?: (runId: string) => void;
  onLaunchNew: () => void;
}

export function getVerdictBadge(verdict?: string | null) {
  const normalized = verdict ? verdict.toLowerCase().trim() : null;
  if (normalized === "ready_for_deployment" || normalized === "ready") {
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
  onOpenPlayground,
  onLaunchNew,
}: RunHistoryTableProps) {
  const demoCount = runs.filter((r) => r.is_demo).length;

  return (
    <div className="space-y-6">
      {/* Overview Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[11px] uppercase tracking-wider text-[#A1A1B5]">
              Total Factory Runs
            </span>
            <Shield className="h-4 w-4 text-[#C5C0FF]" />
          </div>
          <div className="mt-2 flex items-baseline space-x-2">
            <span className="text-2xl font-semibold text-[#F5F5F7]">{runs.length}</span>
            <span className="text-xs text-[#A1A1B5]">persisted & active</span>
          </div>
        </div>

        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[11px] uppercase tracking-wider text-[#A1A1B5]">
              Reference Demonstrations
            </span>
            <Award className="h-4 w-4 text-[#10B981]" />
          </div>
          <div className="mt-2 flex items-baseline space-x-2">
            <span className="text-2xl font-semibold text-[#10B981]">{demoCount} Packages</span>
            <span className="text-xs text-[#A1A1B5]">Immutable Audit Demos</span>
          </div>
        </div>

        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[11px] uppercase tracking-wider text-[#A1A1B5]">
              Evaluation Policy
            </span>
            <FileText className="h-4 w-4 text-[#C5C0FF]" />
          </div>
          <div className="mt-2">
            <span className="text-xs font-semibold text-[#C5C0FF]">
              Deterministic Veto + Frozen Held-Out
            </span>
            <p className="text-[11px] text-[#A1A1B5] mt-0.5">
              Zero fabricated telemetry or unverified citations
            </p>
          </div>
        </div>
      </div>

      {/* My Agents Table */}
      <div className="rounded-xl border border-[#30313B] bg-[#202128] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#30313B] px-6 py-4">
          <div>
            <h2 className="font-display font-semibold text-[#F5F5F7] text-base">
              My Agents — Fleet Directory
            </h2>
            <p className="text-xs text-[#A1A1B5]">
              Inspect generated agents, verified model telemetry, held-out generalization, and readiness status
            </p>
          </div>
          <button
            type="button"
            onClick={onLaunchNew}
            className="rounded-lg bg-[#5940FF] hover:bg-[#8270FF] px-3.5 py-2 text-xs font-semibold text-[#F5F5F7] transition-colors"
          >
            + Launch New Agent Run
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#30313B] bg-[#191A20] uppercase tracking-wider text-[#A1A1B5]">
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
            <tbody className="divide-y divide-[#30313B]/70">
              {runs.map((r) => {
                const isSelected = r.run_id === selectedRunId;
                return (
                  <tr
                    key={r.run_id}
                    className={`transition-colors hover:bg-[#252630] ${
                      isSelected ? "bg-[#5940FF]/10 border-l-2 border-[#5940FF]" : ""
                    }`}
                  >
                    <td className="px-6 py-4">
                      <div className="flex items-center space-x-2">
                        {r.is_demo && (
                          <span className="rounded bg-[#5940FF]/20 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#C5C0FF] border border-[#5940FF]/40">
                            DEMO
                          </span>
                        )}
                        <span className="font-semibold text-[#F5F5F7]">{r.title || r.run_id}</span>
                      </div>
                      <span className="text-[11px] text-[#A1A1B5] font-mono mt-0.5 block">
                        {r.run_id}
                      </span>
                      {r.provider && (
                        <span className="text-[10px] font-mono text-[#C5C0FF]/80 mt-0.5 block">
                          {r.provider} · {r.execution_mode || "model_assisted"}
                        </span>
                      )}
                    </td>

                    <td className="px-6 py-4 max-w-xs truncate text-[#A1A1B5]">
                      {r.brief_excerpt || "No brief excerpt available."}
                    </td>

                    <td className="px-6 py-4">
                      {r.dev_pass_rate !== null ? (
                        <div className="flex items-center space-x-2">
                          <span className="font-mono font-semibold text-[#F5F5F7] text-sm">
                            {(r.dev_pass_rate * 100).toFixed(1)}%
                          </span>
                          <div className="w-14 h-1.5 rounded-full bg-[#131318] overflow-hidden">
                            <div
                              className="h-full bg-[#5940FF] rounded-full"
                              style={{ width: `${Math.min(100, r.dev_pass_rate * 100)}%` }}
                            />
                          </div>
                        </div>
                      ) : (
                        <span className="text-[#A1A1B5]">—</span>
                      )}
                    </td>

                    <td className="px-6 py-4">
                      {r.held_out_pass_rate !== null ? (
                        <span className="font-mono font-semibold text-[#F5F5F7]">
                          {(r.held_out_pass_rate * 100).toFixed(1)}%
                        </span>
                      ) : (
                        <span className="text-[#A1A1B5]">—</span>
                      )}
                    </td>

                    <td className="px-6 py-4">{getVerdictBadge(r.readiness_verdict)}</td>

                    <td className="px-6 py-4 text-[#A1A1B5]">
                      <span className="font-mono text-xs text-[#F5F5F7]">{r.artifacts_count}</span> files
                    </td>

                    <td className="px-6 py-4 text-right">
                      <div className="inline-flex items-center space-x-2">
                        {onOpenPlayground && (
                          <button
                            type="button"
                            onClick={() => onOpenPlayground(r.run_id)}
                            className="inline-flex items-center space-x-1 rounded-lg border border-[#30313B] bg-[#191A20] hover:border-[#8270FF] px-2.5 py-1.5 text-xs font-medium text-[#F5F5F7] transition-colors"
                            title="Open Agent Playground"
                          >
                            <MessageSquare className="h-3.5 w-3.5 text-[#C5C0FF]" />
                            <span>Chat</span>
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => onSelectRun(r.run_id)}
                          className={`inline-flex items-center space-x-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                            isSelected
                              ? "bg-[#5940FF] text-white"
                              : "border border-[#30313B] bg-[#191A20] text-[#F5F5F7] hover:border-[#8270FF]"
                          }`}
                        >
                          <span>{isSelected ? "Inspecting" : "Inspect"}</span>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </button>
                      </div>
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
