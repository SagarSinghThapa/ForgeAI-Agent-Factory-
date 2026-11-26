"use client";

import React, { useState } from "react";
import { CheckCircle2, AlertTriangle, XCircle, ShieldAlert } from "lucide-react";

interface GroundabilityViewerProps {
  data: any;
  runId: string;
}

export function GroundabilityViewer({ data, runId }: GroundabilityViewerProps) {
  const [filter, setFilter] = useState<string>("all");

  if (!data) {
    return (
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-8 text-center text-[#A1A1B5]">
        <p className="text-sm">No groundability report loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const topics = data.topics || [];
  const supportedCount =
    data.supported_count ?? topics.filter((t: any) => t.status === "supported").length;
  const partialCount =
    data.partially_supported_count ??
    topics.filter((t: any) => t.status === "partially_supported").length;
  const unsupportedCount =
    data.unsupported_count ?? topics.filter((t: any) => t.status === "unsupported").length;

  const filteredTopics = topics.filter((t: any) => {
    if (filter === "all") return true;
    return t.status === filter;
  });

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
          <span className="font-mono text-[10px] uppercase tracking-wider text-[#A1A1B5]">
            Overall Feasibility
          </span>
          <div className="mt-2 text-sm font-semibold text-[#F5F5F7] capitalize">
            {data.overall_verdict?.replace(/_/g, " ") || "Feasible"}
          </div>
        </div>

        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] uppercase text-[#10B981]">Supported</span>
            <CheckCircle2 className="h-4 w-4 text-[#10B981]" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-[#10B981]">{supportedCount}</div>
        </div>

        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] uppercase text-[#F59E0B]">Partial</span>
            <AlertTriangle className="h-4 w-4 text-[#F59E0B]" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-[#F59E0B]">{partialCount}</div>
        </div>

        <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] uppercase text-[#EF4444]">Refusal</span>
            <XCircle className="h-4 w-4 text-[#EF4444]" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-[#EF4444]">{unsupportedCount}</div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-b border-[#30313B] pb-3">
        {[
          { id: "all", label: `All Topics (${topics.length})` },
          { id: "supported", label: `Supported (${supportedCount})` },
          { id: "partially_supported", label: `Partially Supported (${partialCount})` },
          { id: "unsupported", label: `Unsupported Boundaries (${unsupportedCount})` },
        ].map((btn) => (
          <button
            key={btn.id}
            type="button"
            onClick={() => setFilter(btn.id)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
              filter === btn.id
                ? "bg-[#5940FF]/20 text-[#C5C0FF] border border-[#5940FF]/50"
                : "text-[#A1A1B5] hover:text-[#F5F5F7] hover:bg-[#202128] border border-transparent"
            }`}
          >
            {btn.label}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {filteredTopics.map((topic: any, idx: number) => {
          const isSupported = topic.status === "supported";
          const isPartial = topic.status === "partially_supported";
          const isUnsupported = topic.status === "unsupported";

          return (
            <div
              key={idx}
              className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-3"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center space-x-2.5">
                  {isSupported ? (
                    <CheckCircle2 className="h-4 w-4 text-[#10B981] shrink-0" />
                  ) : isPartial ? (
                    <AlertTriangle className="h-4 w-4 text-[#F59E0B] shrink-0" />
                  ) : (
                    <ShieldAlert className="h-4 w-4 text-[#EF4444] shrink-0" />
                  )}
                  <h4 className="font-semibold text-[#F5F5F7] text-sm">{topic.topic}</h4>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium border shrink-0 ${
                    isSupported
                      ? "bg-[#10B981]/10 text-[#10B981] border-[#10B981]/30"
                      : isPartial
                      ? "bg-[#F59E0B]/10 text-[#F59E0B] border-[#F59E0B]/30"
                      : "bg-[#EF4444]/10 text-[#EF4444] border-[#EF4444]/30"
                  }`}
                >
                  {isUnsupported ? "Mandatory Refusal" : topic.status}
                </span>
              </div>

              {topic.notes && <p className="text-xs text-[#A1A1B5] pl-6">{topic.notes}</p>}

              {topic.top_evidence && topic.top_evidence.length > 0 && (
                <div className="rounded-lg bg-[#131318] p-3 text-xs border border-[#30313B] space-y-1.5 ml-6">
                  <span className="font-mono text-[#A1A1B5] text-[10px] uppercase tracking-wider block">
                    Grounded Source Evidence:
                  </span>
                  {topic.top_evidence.map((ev: any, i: number) => {
                    const evidenceText =
                      typeof ev === "string" ? ev : ev?.snippet || ev?.text || JSON.stringify(ev);
                    return (
                      <p
                        key={i}
                        className="font-mono text-[#E4E1E9] text-[11px] pl-2 border-l-2 border-[#5940FF]"
                      >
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
