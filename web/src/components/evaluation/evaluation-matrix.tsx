"use client";

import React, { useState } from "react";
import { CheckCircle2, XCircle, Filter, ChevronDown, ChevronRight, PanelRightOpen } from "lucide-react";
import { InspectorPayload } from "@/components/shell/contextual-inspector";

interface EvaluationMatrixProps {
  evalData: any;
  runId: string;
  onInspect?: (payload: InspectorPayload) => void;
}

function renderExpectedFactText(fact: any): string {
  if (typeof fact === "string") return fact;
  if (fact?.statement) return String(fact.statement);
  return JSON.stringify(fact);
}

export function EvaluationMatrix({ evalData, runId, onInspect }: EvaluationMatrixProps) {
  const [selectedPartition, setSelectedPartition] = useState<"dev" | "held_out">("held_out");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [expandedCaseId, setExpandedCaseId] = useState<string | null>(null);

  if (!evalData) {
    return (
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-8 text-center text-[#A1A1B5]">
        <p className="text-sm">No evaluation dataset loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const dev = evalData.dev || {};
  const ho = evalData.held_out || {};
  const hoSummary = ho.summary || {};
  const cases: any[] = selectedPartition === "dev" ? dev.cases || [] : ho.case_results || [];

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

  const openCaseInspector = (cr: any, caseId: string) => {
    if (!onInspect) return;
    const c = cr.case || cr;
    const v = cr.verdict || cr;
    const trace = cr.trace || {};
    const respObj = trace.response || {};
    const respText = respObj.response || (typeof respObj === "string" ? respObj : "");
    const det = v.deterministic_checks || {};

    onInspect({
      title: `Eval Case: ${caseId}`,
      subtitle: `${selectedPartition === "held_out" ? "Held-Out (Frozen)" : "Development"} · ${c.category || "unknown"}`,
      monoBadge: (v.status || (v.passed ? "pass" : "fail")).toUpperCase(),
      content: (
        <div className="space-y-4">
          <div>
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">Question</span>
            <p className="text-xs text-[#F5F5F7] mt-1 leading-relaxed">{c.question}</p>
          </div>

          {c.expected_facts && c.expected_facts.length > 0 && (
            <div>
              <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">Expected Facts</span>
              <ul className="list-disc list-inside text-[#10B981] mt-1 space-y-1 font-mono text-[11px]">
                {c.expected_facts.map((fact: any, i: number) => (
                  <li key={i}>{renderExpectedFactText(fact)}</li>
                ))}
              </ul>
            </div>
          )}

          <div>
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">Agent Response</span>
            <div className="mt-1 rounded-lg border border-[#30313B] bg-[#131318] p-3 font-mono text-[11px] text-[#E4E1E9] whitespace-pre-wrap">
              {respText || "No response recorded."}
            </div>
          </div>

          {Object.keys(det).length > 0 && (
            <div>
              <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">
                Deterministic Guardrail Checks
              </span>
              <div className="mt-1 rounded-lg border border-[#30313B] bg-[#191A20] p-3 font-mono text-[11px] space-y-1">
                {Object.entries(det)
                  .filter(([, val]) => typeof val === "boolean")
                  .map(([key, val]) => (
                    <div key={key} className="flex justify-between">
                      <span className="text-[#A1A1B5]">{key}</span>
                      <span className={val ? "text-[#10B981]" : "text-[#EF4444]"}>
                        {val ? "PASS" : "VETO"}
                      </span>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {(v.explanation || (v.failure_reasons && v.failure_reasons.length > 0)) && (
            <div>
              <span className="font-mono text-[10px] uppercase text-[#EF4444]">
                Judge Verdict Explanation
              </span>
              <div className="mt-1 rounded-lg border border-[#EF4444]/30 bg-[#EF4444]/10 p-3 text-xs text-[#ffb4ab] space-y-1">
                {v.explanation && <p>{v.explanation}</p>}
                {Array.isArray(v.failure_reasons) &&
                  v.failure_reasons.map((r: any, i: number) => (
                    <p key={i}>
                      • {typeof r === "string" ? r : r?.reason || r?.message || JSON.stringify(r)}
                    </p>
                  ))}
              </div>
            </div>
          )}
        </div>
      ),
    });
  };

  return (
    <div className="space-y-6">
      {/* Partition Scorecard Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div
          onClick={() => setSelectedPartition("dev")}
          className={`cursor-pointer rounded-xl border p-5 transition-colors ${
            selectedPartition === "dev"
              ? "border-[#5940FF] bg-[#202128]"
              : "border-[#30313B] bg-[#202128]/60 hover:border-[#8270FF]"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#A1A1B5]">
              Active Development Partition (75%)
            </span>
            <span className="rounded bg-[#131318] border border-[#30313B] px-2 py-0.5 text-xs font-mono text-[#C5C0FF]">
              {dev.total_cases || 0} Cases
            </span>
          </div>
          <div className="mt-3 flex items-baseline space-x-3">
            <span className="text-3xl font-bold text-[#F5F5F7]">
              {dev.pass_rate !== undefined ? `${(dev.pass_rate * 100).toFixed(1)}%` : "N/A"}
            </span>
            <span className="text-xs text-[#10B981] font-semibold">
              {dev.passed_cases || 0} Passed
            </span>
            <span className="text-xs text-[#A1A1B5]">• {dev.failed_cases || 0} Failed</span>
          </div>
          <p className="text-[11px] text-[#A1A1B5] mt-2">
            Targeted by critic-optimizer with max 3 prompt iterations.
          </p>
        </div>

        <div
          onClick={() => setSelectedPartition("held_out")}
          className={`cursor-pointer rounded-xl border p-5 transition-colors ${
            selectedPartition === "held_out"
              ? "border-[#5940FF] bg-[#202128]"
              : "border-[#30313B] bg-[#202128]/60 hover:border-[#8270FF]"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#A1A1B5]">
              Held-Out Test Partition (25% Isolated)
            </span>
            <span className="rounded bg-[#131318] border border-[#30313B] px-2 py-0.5 text-xs font-mono text-[#C5C0FF]">
              {hoSummary.total_cases || ho.total_cases || 0} Cases
            </span>
          </div>
          <div className="mt-3 flex items-baseline space-x-3">
            <span className="text-3xl font-bold text-[#F5F5F7]">
              {hoSummary.pass_rate !== undefined
                ? `${(hoSummary.pass_rate * 100).toFixed(1)}%`
                : "N/A"}
            </span>
            <span className="text-xs text-[#10B981] font-semibold">
              {hoSummary.passed_cases || 0} Passed
            </span>
            <span className="text-xs text-[#A1A1B5]">
              • {hoSummary.failed_cases || 0} Failed
            </span>
          </div>
          <p className="text-[11px] text-[#A1A1B5] mt-2">
            Strictly sequestered from optimizer. Measures zero-overfitting generalization.
          </p>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#30313B] pb-3">
        <div className="flex items-center space-x-2">
          <Filter className="h-4 w-4 text-[#A1A1B5]" />
          <span className="text-xs font-medium text-[#F5F5F7]">
            Viewing {selectedPartition === "dev" ? "Development Partition" : "Held-Out Partition"} (
            {filteredCases.length} cases)
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter evaluation verdicts"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-[#30313B] bg-[#191A20] px-2.5 py-1.5 text-xs text-[#F5F5F7] focus:outline-none focus:border-[#8270FF]"
          >
            <option value="all">All Verdicts</option>
            <option value="pass">Passed Only</option>
            <option value="fail">Failed Only</option>
          </select>

          <select
            aria-label="Filter evaluation categories"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-lg border border-[#30313B] bg-[#191A20] px-2.5 py-1.5 text-xs text-[#F5F5F7] focus:outline-none focus:border-[#8270FF]"
          >
            <option value="all">All Categories</option>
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

      {/* Evaluation Cases Accordion List + Inspector Trigger */}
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
              className={`rounded-xl border transition-colors ${
                isPassed
                  ? "border-[#30313B] bg-[#202128]"
                  : "border-[#EF4444]/40 bg-[#EF4444]/5"
              }`}
            >
              <div
                onClick={() => {
                  setExpandedCaseId(isExpanded ? null : caseId);
                  if (!isExpanded && onInspect) {
                    openCaseInspector(cr, caseId);
                  }
                }}
                className="flex items-center justify-between gap-3 p-4 cursor-pointer hover:bg-[#252630] rounded-xl"
              >
                <div className="flex items-center space-x-3 min-w-0">
                  {isPassed ? (
                    <CheckCircle2 className="h-4 w-4 text-[#10B981] shrink-0" />
                  ) : (
                    <XCircle className="h-4 w-4 text-[#EF4444] shrink-0" />
                  )}
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-[#F5F5F7]">
                        {caseId}
                      </span>
                      <span className="rounded bg-[#131318] px-2 py-0.5 font-mono text-[10px] text-[#C5C0FF] border border-[#30313B]">
                        {c.category}
                      </span>
                    </div>
                    <p className="text-xs text-[#A1A1B5] mt-1 line-clamp-1">{c.question}</p>
                  </div>
                </div>

                <div className="flex items-center space-x-2.5 shrink-0">
                  {onInspect && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        openCaseInspector(cr, caseId);
                      }}
                      className="hidden sm:inline-flex items-center space-x-1 rounded-md border border-[#30313B] bg-[#191A20] hover:border-[#8270FF] px-2 py-1 text-[11px] text-[#C5C0FF]"
                    >
                      <PanelRightOpen className="h-3 w-3" />
                      <span>Inspect</span>
                    </button>
                  )}
                  <span
                    className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                      isPassed
                        ? "bg-[#10B981]/10 text-[#10B981] border border-[#10B981]/30"
                        : "bg-[#EF4444]/10 text-[#EF4444] border border-[#EF4444]/30"
                    }`}
                  >
                    {isPassed ? "PASS" : "FAIL"}
                  </span>
                  {isExpanded ? (
                    <ChevronDown className="h-4 w-4 text-[#A1A1B5]" />
                  ) : (
                    <ChevronRight className="h-4 w-4 text-[#A1A1B5]" />
                  )}
                </div>
              </div>

              {isExpanded && (
                <div className="border-t border-[#30313B] p-5 space-y-4 bg-[#131318] text-xs rounded-b-xl">
                  <div>
                    <span className="font-mono text-[#A1A1B5] uppercase tracking-wider text-[10px]">
                      Test Query:
                    </span>
                    <p className="text-[#F5F5F7] mt-1 font-medium">{c.question}</p>
                  </div>

                  {c.expected_facts && c.expected_facts.length > 0 && (
                    <div>
                      <span className="font-mono text-[#A1A1B5] uppercase tracking-wider text-[10px]">
                        Expected Facts:
                      </span>
                      <ul className="list-disc list-inside text-[#10B981] mt-1 space-y-0.5 font-mono text-[11px]">
                        {c.expected_facts.map((fact: any, i: number) => (
                          <li key={i} className="leading-relaxed">
                            <span>{renderExpectedFactText(fact)}</span>
                            {fact?.is_negative && (
                              <span className="ml-2 rounded bg-[#EF4444]/20 px-1 py-0.5 text-[9px] text-[#EF4444] font-sans">
                                Refusal Condition
                              </span>
                            )}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div>
                    <span className="font-mono text-[#A1A1B5] uppercase tracking-wider text-[10px]">
                      Agent Response:
                    </span>
                    <div className="mt-1 rounded-lg bg-[#202128] p-3 text-[#E4E1E9] border border-[#30313B] font-mono text-[11px] whitespace-pre-wrap">
                      {respText || "No response recorded."}
                    </div>
                  </div>

                  {v.failure_reasons && v.failure_reasons.length > 0 && (
                    <div>
                      <span className="font-mono text-[#EF4444] uppercase tracking-wider text-[10px]">
                        Judge Failure Diagnosis:
                      </span>
                      <div className="mt-1 rounded-lg bg-[#EF4444]/10 p-3 text-[#ffb4ab] border border-[#EF4444]/30 text-[11px] space-y-1">
                        {v.failure_reasons.map((r: any, i: number) => (
                          <p key={i}>
                            •{" "}
                            {typeof r === "string" ? r : r?.reason || r?.message || JSON.stringify(r)}
                          </p>
                        ))}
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
