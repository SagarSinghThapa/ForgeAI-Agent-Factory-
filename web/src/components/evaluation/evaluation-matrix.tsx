"use client";

import React, { useState } from "react";
import { CheckCircle2, XCircle, AlertCircle, Filter, ChevronDown, ChevronRight, Scale } from "lucide-react";

interface EvaluationMatrixProps {
  evalData: any;
  runId: string;
}

export function EvaluationMatrix({ evalData, runId }: EvaluationMatrixProps) {
  const [selectedPartition, setSelectedPartition] = useState<"dev" | "held_out">("held_out");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [expandedCaseId, setExpandedCaseId] = useState<string | null>(null);

  if (!evalData) {
    return (
      <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-8 text-center text-slate-400">
        <p className="text-sm">No evaluation dataset loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const dev = evalData.dev || {};
  const ho = evalData.held_out || {};
  const hoSummary = ho.summary || {};
  const cases: any[] = selectedPartition === "dev" ? (dev.cases || []) : (ho.case_results || []);

  const filteredCases = cases.filter((cr: any) => {
    const c = cr.case || cr;
    const v = cr.verdict || cr;
    const category = c.category || "unknown";
    const status = v.status || (v.passed ? "pass" : "fail");

    if (categoryFilter !== "all" && category !== categoryFilter) return false;
    if (statusFilter !== "all") {
      if (statusFilter === "pass" && status !== "pass") return false;
      if (statusFilter === "fail" && status === "pass") return false;
    }
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Comparative Scorecard */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {/* Development Partition Card */}
        <div
          onClick={() => setSelectedPartition("dev")}
          className={`cursor-pointer rounded-xl border p-5 shadow-sm transition-all ${
            selectedPartition === "dev"
              ? "border-marine-500 bg-navy-900/90 shadow-marine-500/10"
              : "border-navy-800 bg-navy-900/50 hover:border-navy-700"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Active Development Partition (75%)
            </span>
            <span className="rounded bg-navy-800 px-2 py-0.5 text-xs font-mono text-slate-300">
              {dev.total_cases || 0} Cases
            </span>
          </div>
          <div className="mt-3 flex items-baseline space-x-3">
            <span className="text-3xl font-extrabold text-white">
              {dev.pass_rate !== undefined ? `${(dev.pass_rate * 100).toFixed(1)}%` : "N/A"}
            </span>
            <span className="text-xs text-emerald-400 font-semibold">
              {dev.passed_cases || 0} Passed
            </span>
            <span className="text-xs text-slate-400">
              • {dev.failed_cases || 0} Failed
            </span>
          </div>
          <p className="text-[11px] text-slate-400 mt-2">
            Targeted by critic-optimizer with max 3 prompt iterations.
          </p>
        </div>

        {/* Held-Out Partition Card */}
        <div
          onClick={() => setSelectedPartition("held_out")}
          className={`cursor-pointer rounded-xl border p-5 shadow-sm transition-all ${
            selectedPartition === "held_out"
              ? "border-marine-500 bg-navy-900/90 shadow-marine-500/10"
              : "border-navy-800 bg-navy-900/50 hover:border-navy-700"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Held-Out Test Partition (25% Isolated)
            </span>
            <span className="rounded bg-navy-800 px-2 py-0.5 text-xs font-mono text-slate-300">
              {hoSummary.total_cases || ho.total_cases || 0} Cases
            </span>
          </div>
          <div className="mt-3 flex items-baseline space-x-3">
            <span className="text-3xl font-extrabold text-white">
              {hoSummary.pass_rate !== undefined
                ? `${(hoSummary.pass_rate * 100).toFixed(1)}%`
                : "N/A"}
            </span>
            <span className="text-xs text-emerald-400 font-semibold">
              {hoSummary.passed_cases || 0} Passed
            </span>
            <span className="text-xs text-slate-400">
              • {hoSummary.failed_cases || 0} Failed
            </span>
          </div>
          <p className="text-[11px] text-slate-400 mt-2">
            Strictly sequestered from optimizer. Measures zero-overfitting generalization.
          </p>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-navy-800 pb-3">
        <div className="flex items-center space-x-2">
          <Filter className="h-4 w-4 text-slate-400" />
          <span className="text-xs font-semibold text-slate-300">
            Viewing {selectedPartition === "dev" ? "Development Partition" : "Held-Out Partition"} ({filteredCases.length} cases)
          </span>
        </div>

        <div className="flex items-center space-x-2">
          {/* Status Filter */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-navy-700 bg-navy-950 px-2.5 py-1 text-xs text-slate-200 focus:outline-none focus:border-marine-500"
          >
            <option value="all">All Verdicts</option>
            <option value="pass">Passed Only</option>
            <option value="fail">Failed Only</option>
          </select>

          {/* Category Filter */}
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-md border border-navy-700 bg-navy-950 px-2.5 py-1 text-xs text-slate-200 focus:outline-none focus:border-marine-500"
          >
            <option value="all">All 7 Categories</option>
            <option value="single_doc_fact">Single-Doc Fact</option>
            <option value="multi_fact">Multi-Fact</option>
            <option value="cross_doc">Cross-Doc</option>
            <option value="ambiguous">Ambiguous</option>
            <option value="unsupported">Unsupported</option>
            <option value="out_of_scope_refusal">Out-of-Scope Refusal</option>
            <option value="tool_use">Tool-Use</option>
          </select>
        </div>
      </div>

      {/* Test Cases Table / Accordion */}
      <div className="space-y-3">
        {filteredCases.map((cr: any, idx: number) => {
          const c = cr.case || cr;
          const v = cr.verdict || cr;
          const trace = cr.trace || {};
          const respObj = trace.response || {};
          const respText = respObj.response || (typeof respObj === "string" ? respObj : "");

          const caseId = c.case_id || `case_${idx}`;
          const isPassed = v.status === "pass" || v.passed === true;
          const isExpanded = expandedCaseId === caseId;

          return (
            <div
              key={caseId}
              className={`rounded-xl border transition-all ${
                isPassed ? "border-navy-800 bg-navy-900/60" : "border-rose-500/30 bg-rose-500/5"
              }`}
            >
              <div
                onClick={() => setExpandedCaseId(isExpanded ? null : caseId)}
                className="flex items-center justify-between p-4 cursor-pointer hover:bg-navy-800/40"
              >
                <div className="flex items-center space-x-3">
                  {isPassed ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                  ) : (
                    <XCircle className="h-4 w-4 text-rose-400 shrink-0" />
                  )}
                  <div>
                    <span className="font-mono text-xs font-bold text-white mr-2">{caseId}</span>
                    <span className="rounded bg-navy-800 px-2 py-0.5 text-[10px] font-semibold text-slate-300 border border-navy-700">
                      {c.category}
                    </span>
                    <p className="text-xs text-slate-300 mt-1 line-clamp-1">{c.question}</p>
                  </div>
                </div>

                <div className="flex items-center space-x-3 shrink-0">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      isPassed
                        ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                        : "bg-rose-500/15 text-rose-400 border border-rose-500/30"
                    }`}
                  >
                    {isPassed ? "PASS" : "FAIL"}
                  </span>
                  {isExpanded ? (
                    <ChevronDown className="h-4 w-4 text-slate-400" />
                  ) : (
                    <ChevronRight className="h-4 w-4 text-slate-400" />
                  )}
                </div>
              </div>

              {/* Expanded Inspection Drawer */}
              {isExpanded && (
                <div className="border-t border-navy-800/80 p-5 space-y-4 bg-navy-950/70 text-xs">
                  {/* Full Question */}
                  <div>
                    <span className="font-bold text-slate-400 uppercase tracking-wider text-[10px]">
                      Test Query:
                    </span>
                    <p className="text-white mt-1 font-medium">{c.question}</p>
                  </div>

                  {/* Expected Facts */}
                  {c.expected_facts && c.expected_facts.length > 0 && (
                    <div>
                      <span className="font-bold text-slate-400 uppercase tracking-wider text-[10px]">
                        Expected Facts:
                      </span>
                      <ul className="list-disc list-inside text-emerald-300 mt-1 space-y-0.5 font-mono text-[11px]">
                        {c.expected_facts.map((fact: any, i: number) => {
                          const factText =
                            typeof fact === "string"
                              ? fact
                              : fact?.statement || (typeof fact === "object" ? JSON.stringify(fact) : String(fact));
                          return (
                            <li key={i} className="leading-relaxed">
                              <span>{factText}</span>
                              {fact?.is_negative && (
                                <span className="ml-2 rounded bg-rose-500/20 px-1 py-0.2 text-[9px] text-rose-400 font-sans">
                                  Refusal Condition
                                </span>
                              )}
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  )}

                  {/* Actual Agent Response */}
                  <div>
                    <span className="font-bold text-slate-400 uppercase tracking-wider text-[10px]">
                      Agent Response:
                    </span>
                    <div className="mt-1 rounded-lg bg-navy-900 p-3 text-slate-200 border border-navy-800 font-mono text-[11px] whitespace-pre-wrap">
                      {respText || "No response recorded."}
                    </div>
                  </div>

                  {/* Failure Explanations if any */}
                  {v.failure_reasons && v.failure_reasons.length > 0 && (
                    <div>
                      <span className="font-bold text-rose-400 uppercase tracking-wider text-[10px]">
                        Judge Failure Diagnosis:
                      </span>
                      <div className="mt-1 rounded-lg bg-rose-500/10 p-3 text-rose-300 border border-rose-500/20 text-[11px] space-y-1">
                        {v.failure_reasons.map((r: any, i: number) => {
                          const reasonText = typeof r === "string" ? r : r?.reason || r?.message || JSON.stringify(r);
                          return <p key={i}>• {reasonText}</p>;
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
