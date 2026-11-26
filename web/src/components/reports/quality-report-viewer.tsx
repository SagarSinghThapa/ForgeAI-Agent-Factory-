"use client";

import React, { useState } from "react";
import {
  FileText,
  Award,
  BookOpen,
  Download,
  PanelRightOpen,
  AlertTriangle,
} from "lucide-react";
import { InspectorPayload } from "@/components/shell/contextual-inspector";
import { SafeMarkdown } from "@/components/reports/safe-markdown";

interface QualityReportViewerProps {
  reportData: any;
  runId: string;
  onInspect?: (payload: InspectorPayload) => void;
}

export function QualityReportViewer({ reportData, runId, onInspect }: QualityReportViewerProps) {
  const [activeView, setActiveView] = useState<"markdown" | "audit_memo" | "json">("markdown");

  if (!reportData) {
    return (
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-8 text-center text-[#A1A1B5]">
        <p className="text-sm">No quality report loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const { quality_report, markdown_report, audit_memo } = reportData;

  const openAuditInspector = (tab: "markdown" | "audit_memo" | "json") => {
    setActiveView(tab);
    if (!onInspect) return;
    onInspect({
      title:
        tab === "audit_memo"
          ? "Forensic Audit Memo"
          : tab === "json"
          ? "Quality Report Raw JSON"
          : "Full Quality Report (Markdown)",
      subtitle: quality_report?.agent_name || runId,
      monoBadge: quality_report?.readiness_verdict || "report",
      content:
        tab === "json" ? (
          <pre className="rounded-lg border border-[#30313B] bg-[#131318] p-4 font-mono text-[11px] text-[#E4E1E9] whitespace-pre-wrap overflow-x-auto">
            {JSON.stringify(quality_report, null, 2)}
          </pre>
        ) : (
          <div className="rounded-lg border border-[#30313B] bg-[#131318] p-4 overflow-x-auto">
            <SafeMarkdown content={tab === "audit_memo" ? audit_memo : markdown_report} />
          </div>
        ),
    });
  };

  const handleExportReport = () => {
    const content =
      markdown_report || JSON.stringify(quality_report || reportData, null, 2);
    const mime = markdown_report ? "text/markdown" : "application/json";
    const ext = markdown_report ? "md" : "json";
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${runId}_quality_report.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#30313B] pb-4">
        <div>
          <h2 className="font-display text-lg font-semibold text-[#F5F5F7] flex items-center space-x-2">
            <Award className="h-5 w-5 text-[#C5C0FF]" />
            <span>Honest Evaluation & Verification Report</span>
          </h2>
          <p className="text-xs text-[#A1A1B5] mt-0.5">
            Candid evaluation scorecards, verified telemetry, and unresolved failure diagnostics.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {audit_memo && (
            <button
              type="button"
              onClick={() => setActiveView("audit_memo")}
              className={`flex items-center space-x-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                activeView === "audit_memo"
                  ? "bg-[#5940FF] text-white"
                  : "border border-[#30313B] bg-[#202128] text-[#A1A1B5] hover:text-white"
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" />
              <span>Forensic Audit Memo</span>
            </button>
          )}

          {markdown_report && (
            <button
              type="button"
              onClick={() => setActiveView("markdown")}
              className={`flex items-center space-x-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                activeView === "markdown"
                  ? "bg-[#5940FF] text-white"
                  : "border border-[#30313B] bg-[#202128] text-[#A1A1B5] hover:text-white"
              }`}
            >
              <FileText className="h-3.5 w-3.5" />
              <span>Full Quality Report</span>
            </button>
          )}

          {quality_report && (
            <button
              type="button"
              onClick={() => setActiveView("json")}
              className={`flex items-center space-x-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                activeView === "json"
                  ? "bg-[#5940FF] text-white"
                  : "border border-[#30313B] bg-[#202128] text-[#A1A1B5] hover:text-white"
              }`}
            >
              <span>Raw JSON</span>
            </button>
          )}

          {onInspect && (
            <button
              type="button"
              onClick={() => openAuditInspector(activeView)}
              className="flex items-center space-x-1.5 rounded-lg border border-[#30313B] bg-[#191A20] hover:border-[#8270FF] px-3 py-1.5 text-xs font-medium text-[#C5C0FF]"
            >
              <PanelRightOpen className="h-3.5 w-3.5" />
              <span>Inspect Side Drawer</span>
            </button>
          )}

          <button
            type="button"
            onClick={handleExportReport}
            className="flex items-center space-x-1.5 rounded-lg border border-[#30313B] bg-[#202128] hover:border-[#8270FF] px-3 py-1.5 text-xs font-medium text-[#F5F5F7]"
          >
            <Download className="h-3.5 w-3.5 text-[#C5C0FF]" />
            <span>Export</span>
          </button>
        </div>
      </div>

      {/* Overview Telemetry Cards */}
      {quality_report && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">Dev Pass Rate</span>
            <div className="mt-1 text-2xl font-semibold text-[#F5F5F7]">
              {quality_report.final_dev_pass_rate != null
                ? `${(quality_report.final_dev_pass_rate * 100).toFixed(1)}%`
                : "N/A"}
            </div>
          </div>
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">
              Held-Out Generalization
            </span>
            <div className="mt-1 text-2xl font-semibold text-[#C5C0FF]">
              {quality_report.held_out_pass_rate != null
                ? `${(quality_report.held_out_pass_rate * 100).toFixed(1)}%`
                : "N/A"}
            </div>
          </div>
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">
              Provider & Mode
            </span>
            <div className="mt-1 font-mono text-xs text-[#F5F5F7]">
              {quality_report.provider || "deterministic"} ·{" "}
              {quality_report.execution_mode || "model_assisted"}
            </div>
          </div>
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
            <span className="font-mono text-[10px] uppercase text-[#A1A1B5]">
              Readiness Verdict
            </span>
            <div className="mt-1 inline-flex items-center space-x-1.5 text-xs font-semibold text-[#F59E0B]">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
              <span>{quality_report.readiness_verdict || "needs_human_review"}</span>
            </div>
          </div>
        </div>
      )}

      {/* Report Content */}
      {activeView === "audit_memo" && audit_memo && (
        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5">
          <div className="bg-[#131318] p-5 rounded-lg border border-[#30313B] overflow-x-auto">
            <SafeMarkdown content={audit_memo} />
          </div>
        </div>
      )}

      {activeView === "markdown" && markdown_report && (
        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5">
          <div className="bg-[#131318] p-5 rounded-lg border border-[#30313B] overflow-x-auto">
            <SafeMarkdown content={markdown_report} />
          </div>
        </div>
      )}

      {activeView === "json" && quality_report && (
        <div className="rounded-xl border border-[#30313B] bg-[#131318] p-5 font-mono text-xs text-[#E4E1E9] overflow-x-auto max-h-[600px]">
          <pre>{JSON.stringify(quality_report, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
