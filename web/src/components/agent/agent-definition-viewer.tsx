"use client";

import React, { useState } from "react";
import { Terminal, Shield, Wrench, Database, Copy, Check, FileJson, Download } from "lucide-react";

interface AgentDefinitionViewerProps {
  agent: any;
  runId: string;
}

export function AgentDefinitionViewer({ agent, runId }: AgentDefinitionViewerProps) {
  const [copied, setCopied] = useState(false);
  const [showJson, setShowJson] = useState(false);

  if (!agent) {
    return (
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-8 text-center text-[#A1A1B5]">
        <p className="text-sm">No agent definition loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const handleCopy = () => {
    navigator.clipboard.writeText(JSON.stringify(agent, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadJson = () => {
    const blob = new Blob([JSON.stringify(agent, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${runId}_agent_definition.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const tools = agent.tools || [];
  const retrieval = agent.retrieval_config || {};
  const refusals = agent.refusal_boundaries || [];
  const approvedScope = agent.approved_scope || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-display font-semibold text-[#F5F5F7] text-base">
              {agent.name || "ForgeAI Autonomous Assistant"}
            </span>
            <span className="rounded bg-[#5940FF]/20 px-2 py-0.5 text-xs font-mono font-semibold text-[#C5C0FF] border border-[#5940FF]/40">
              v{agent.version || "1.0.0"}
            </span>
          </div>
          <p className="text-xs text-[#A1A1B5] font-mono mt-0.5">
            ID: {agent.agent_id} · Standalone Bundle: artifacts/runs/{runId}/runnable_agent/
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowJson(!showJson)}
            className="flex items-center space-x-1.5 rounded-lg border border-[#30313B] bg-[#191A20] px-3 py-1.5 text-xs font-medium text-[#F5F5F7] hover:border-[#8270FF] transition-colors"
          >
            <FileJson className="h-3.5 w-3.5 text-[#C5C0FF]" />
            <span>{showJson ? "Structured View" : "View Raw JSON"}</span>
          </button>
          <button
            type="button"
            onClick={handleCopy}
            className="flex items-center space-x-1.5 rounded-lg border border-[#30313B] bg-[#191A20] px-3 py-1.5 text-xs font-medium text-[#F5F5F7] hover:border-[#8270FF] transition-colors"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-[#10B981]" /> : <Copy className="h-3.5 w-3.5" />}
            <span>{copied ? "Copied" : "Copy JSON"}</span>
          </button>
          <button
            type="button"
            onClick={handleDownloadJson}
            className="flex items-center space-x-1.5 rounded-lg bg-[#5940FF] hover:bg-[#8270FF] px-3 py-1.5 text-xs font-semibold text-[#F5F5F7] transition-colors"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export JSON</span>
          </button>
        </div>
      </div>

      {showJson ? (
        <div className="rounded-xl border border-[#30313B] bg-[#131318] p-5 font-mono text-xs text-[#E4E1E9] overflow-x-auto max-h-[600px]">
          <pre>{JSON.stringify(agent, null, 2)}</pre>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-3">
              <div className="flex items-center space-x-2 border-b border-[#30313B] pb-3">
                <Terminal className="h-4 w-4 text-[#C5C0FF]" />
                <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#F5F5F7]">
                  Synthesized System Prompt
                </h3>
              </div>
              <div className="rounded-lg bg-[#131318] p-4 font-mono text-xs text-[#E4E1E9] whitespace-pre-wrap leading-relaxed border border-[#30313B]">
                {agent.system_prompt}
              </div>
            </div>

            {approvedScope.length > 0 && (
              <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-3">
                <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#10B981]">
                  Approved Operational Scope
                </h3>
                <div className="flex flex-wrap gap-2">
                  {approvedScope.map((item: any, idx: number) => (
                    <span
                      key={idx}
                      className="rounded-md border border-[#10B981]/30 bg-[#10B981]/10 px-2.5 py-1 text-xs text-[#10B981]"
                    >
                      {typeof item === "string" ? item : JSON.stringify(item)}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-3">
              <div className="flex items-center space-x-2 border-b border-[#30313B] pb-3">
                <Shield className="h-4 w-4 text-[#EF4444]" />
                <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#F5F5F7]">
                  Enforced Refusal Boundaries
                </h3>
              </div>
              <div className="flex flex-wrap gap-2">
                {refusals.length > 0 ? (
                  refusals.map((refusal: any, i: number) => {
                    const refusalText =
                      typeof refusal === "string"
                        ? refusal
                        : refusal?.topic || refusal?.boundary || JSON.stringify(refusal);
                    return (
                      <span
                        key={i}
                        className="rounded-md border border-[#EF4444]/30 bg-[#EF4444]/10 px-2.5 py-1 text-xs font-medium text-[#ffb4ab]"
                      >
                        {refusalText}
                      </span>
                    );
                  })
                ) : (
                  <span className="text-xs text-[#A1A1B5]">None explicitly configured.</span>
                )}
              </div>
            </div>
          </div>

          <div className="space-y-6">
            <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-3">
              <div className="flex items-center space-x-2 border-b border-[#30313B] pb-3">
                <Database className="h-4 w-4 text-[#C5C0FF]" />
                <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#F5F5F7]">
                  Retrieval Config
                </h3>
              </div>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between py-1 border-b border-[#30313B]">
                  <span className="text-[#A1A1B5]">Chunk Size</span>
                  <span className="font-mono font-semibold text-[#F5F5F7]">
                    {retrieval.chunk_size || 500} chars
                  </span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#30313B]">
                  <span className="text-[#A1A1B5]">Chunk Overlap</span>
                  <span className="font-mono font-semibold text-[#F5F5F7]">
                    {retrieval.chunk_overlap || 50} chars
                  </span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#30313B]">
                  <span className="text-[#A1A1B5]">Retrieval Top-K</span>
                  <span className="font-mono font-semibold text-[#C5C0FF]">
                    {retrieval.top_k || 5} chunks
                  </span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-[#A1A1B5]">Require Citations</span>
                  <span className="font-mono font-semibold text-[#10B981]">
                    {retrieval.require_citations !== false ? "true" : "false"}
                  </span>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-3">
              <div className="flex items-center space-x-2 border-b border-[#30313B] pb-3">
                <Wrench className="h-4 w-4 text-[#F59E0B]" />
                <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#F5F5F7]">
                  Attached Safe Tools
                </h3>
              </div>
              <div className="space-y-2">
                {tools.length > 0 ? (
                  tools.map((tool: any, i: number) => (
                    <div
                      key={i}
                      className="rounded-lg bg-[#131318] p-2.5 border border-[#30313B] text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold text-[#C5C0FF]">
                          {tool.tool_name || tool.name}
                        </span>
                        <span className="text-[10px] text-[#10B981] bg-[#10B981]/10 px-1.5 py-0.5 rounded border border-[#10B981]/30 font-mono">
                          APPROVED
                        </span>
                      </div>
                      <p className="text-[11px] text-[#A1A1B5]">{tool.description}</p>
                    </div>
                  ))
                ) : (
                  <span className="text-xs text-[#A1A1B5]">No external tools attached.</span>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
