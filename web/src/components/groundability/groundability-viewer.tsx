"use client";

import React, { useState } from "react";
import { CheckCircle2, AlertTriangle, XCircle, Search, ShieldAlert, FileText } from "lucide-react";

interface GroundabilityViewerProps {
  data: any;
  runId: string;
}

export function GroundabilityViewer({ data, runId }: GroundabilityViewerProps) {
  const [filter, setFilter] = useState<string>("all");

  if (!data) {
    return (
      <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-8 text-center text-slate-400">
        <p className="text-sm">No groundability report loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const topics = data.topics || [];
  const supportedCount = data.supported_count ?? topics.filter((t: any) => t.status === "supported").length;
  const partialCount = data.partially_supported_count ?? topics.filter((t: any) => t.status === "partially_supported").length;
  const unsupportedCount = data.unsupported_count ?? topics.filter((t: any) => t.status === "unsupported").length;

  const filteredTopics = topics.filter((t: any) => {
    if (filter === "all") return true;
    return t.status === filter;
  });

  return (
    <div className="space-y-6">
      {/* Metrics Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-4">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Overall Feasibility</span>
          <div className="mt-2 text-sm font-bold text-white capitalize">
            {data.overall_verdict?.replace("_", " ") || "Feasible"}
          </div>
        </div>

        <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-emerald-400">Supported Topics</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-emerald-400">{supportedCount}</div>
        </div>

        <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-amber-400">Partially Supported</span>
            <AlertTriangle className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-amber-400">{partialCount}</div>
        </div>

        <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-rose-400">Refusal Boundaries</span>
            <XCircle className="h-4 w-4 text-rose-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-rose-400">{unsupportedCount}</div>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center space-x-2 border-b border-navy-800 pb-3">
        {[
          { id: "all", label: `All Topics (${topics.length})` },
          { id: "supported", label: `Supported (${supportedCount})` },
          { id: "partially_supported", label: `Partially Supported (${partialCount})` },
          { id: "unsupported", label: `Unsupported Boundaries (${unsupportedCount})` },
        ].map((btn) => (
          <button
            key={btn.id}
            onClick={() => setFilter(btn.id)}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-all ${
              filter === btn.id
                ? "bg-marine-500/20 text-marine-300 border border-marine-500/40"
                : "text-slate-400 hover:text-white hover:bg-navy-800"
            }`}
          >
            {btn.label}
          </button>
        ))}
      </div>

      {/* Topics List */}
      <div className="space-y-3">
        {filteredTopics.map((topic: any, idx: number) => {
          const isSupported = topic.status === "supported";
          const isPartial = topic.status === "partially_supported";
          const isUnsupported = topic.status === "unsupported";

          return (
            <div
              key={idx}
              className="rounded-xl border border-navy-800 bg-navy-900/80 p-5 shadow-sm space-y-3"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center space-x-2.5">
                  {isSupported ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                  ) : isPartial ? (
                    <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0" />
                  ) : (
                    <ShieldAlert className="h-4 w-4 text-rose-400 shrink-0" />
                  )}
                  <h4 className="font-semibold text-white text-sm">{topic.topic}</h4>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold border ${
                    isSupported
                      ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30"
                      : isPartial
                      ? "bg-amber-500/15 text-amber-400 border-amber-500/30"
                      : "bg-rose-500/15 text-rose-400 border-rose-500/30"
                  }`}
                >
                  {isUnsupported ? "Mandatory Refusal" : topic.status}
                </span>
              </div>

              {topic.notes && (
                <p className="text-xs text-slate-300 pl-6.5">{topic.notes}</p>
              )}

              {/* Supporting Evidence Snippets */}
              {topic.top_evidence && topic.top_evidence.length > 0 && (
                <div className="rounded-lg bg-navy-950 p-3 text-xs border border-navy-800 space-y-1.5 ml-6">
                  <span className="font-bold text-slate-400 text-[11px] uppercase tracking-wider block">
                    Grounded Source Evidence:
                  </span>
                  {topic.top_evidence.map((ev: any, i: number) => {
                    const evidenceText =
                      typeof ev === "string" ? ev : ev?.snippet || ev?.text || JSON.stringify(ev);
                    return (
                      <p key={i} className="font-mono text-slate-300 text-[11px] pl-2 border-l-2 border-marine-500/50">
                        &quot;{evidenceText}&quot;
                      </p>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
