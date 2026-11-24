"use client";

import React, { useState } from "react";
import { FileText, ShieldAlert, Award, CheckCircle2, AlertTriangle, BookOpen } from "lucide-react";

interface QualityReportViewerProps {
  reportData: any;
  runId: string;
}

export function QualityReportViewer({ reportData, runId }: QualityReportViewerProps) {
  const [activeView, setActiveView] = useState<"markdown" | "audit_memo" | "json">("markdown");

  if (!reportData) {
    return (
      <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-8 text-center text-slate-400">
        <p className="text-sm">No quality report loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const { quality_report, markdown_report, audit_memo } = reportData;

  return (
    <div className="space-y-6">
      {/* Header View Switcher */}
      <div className="flex items-center justify-between border-b border-navy-800 pb-4">
        <div>
          <h2 className="text-base font-bold text-white flex items-center space-x-2">
            <Award className="h-5 w-5 text-marine-400" />
            <span>Honest Evaluation & Verification Report</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Cryptographic proof of zero score fabrication with candid disclosure of failure bottlenecks.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          {audit_memo && (
            <button
              onClick={() => setActiveView("audit_memo")}
              className={`flex items-center space-x-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-all ${
                activeView === "audit_memo"
                  ? "bg-marine-500 text-white shadow-sm"
                  : "border border-navy-700 bg-navy-800 text-slate-300 hover:text-white"
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" />
              <span>Forensic Audit Memo</span>
            </button>
          )}

          {markdown_report && (
            <button
              onClick={() => setActiveView("markdown")}
              className={`flex items-center space-x-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-all ${
                activeView === "markdown"
                  ? "bg-marine-500 text-white shadow-sm"
                  : "border border-navy-700 bg-navy-800 text-slate-300 hover:text-white"
              }`}
            >
              <FileText className="h-3.5 w-3.5" />
              <span>Full Quality Report</span>
            </button>
          )}

          {quality_report && (
            <button
              onClick={() => setActiveView("json")}
              className={`flex items-center space-x-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-all ${
                activeView === "json"
                  ? "bg-marine-500 text-white shadow-sm"
                  : "border border-navy-700 bg-navy-800 text-slate-300 hover:text-white"
              }`}
            >
              <span>Raw JSON</span>
            </button>
          )}
        </div>
      </div>

      {/* Content Rendering */}
      {activeView === "audit_memo" && audit_memo && (
        <div className="rounded-xl border border-navy-800 bg-navy-900/80 p-6 shadow-sm font-sans text-xs text-slate-200 leading-relaxed max-w-none">
          <div className="whitespace-pre-wrap font-mono text-[11px] leading-relaxed bg-navy-950 p-5 rounded-lg border border-navy-800/80 overflow-x-auto">
            {audit_memo}
          </div>
        </div>
      )}

      {activeView === "markdown" && markdown_report && (
        <div className="rounded-xl border border-navy-800 bg-navy-900/80 p-6 shadow-sm font-sans text-xs text-slate-200 leading-relaxed max-w-none">
          <div className="whitespace-pre-wrap font-mono text-[11px] leading-relaxed bg-navy-950 p-5 rounded-lg border border-navy-800/80 overflow-x-auto">
            {markdown_report}
          </div>
        </div>
      )}

      {activeView === "json" && quality_report && (
        <div className="rounded-xl border border-navy-800 bg-navy-950 p-5 font-mono text-xs text-slate-300 overflow-x-auto max-h-[600px]">
          <pre>{JSON.stringify(quality_report, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
