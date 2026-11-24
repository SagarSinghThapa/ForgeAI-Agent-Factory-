"use client";

import React, { useState } from "react";
import { Terminal, Shield, Wrench, Database, Copy, Check, FileJson } from "lucide-react";

interface AgentDefinitionViewerProps {
  agent: any;
  runId: string;
}

export function AgentDefinitionViewer({ agent, runId }: AgentDefinitionViewerProps) {
  const [copied, setCopied] = useState(false);
  const [showJson, setShowJson] = useState(false);

  if (!agent) {
    return (
      <div className="rounded-xl border border-navy-800 bg-navy-900/60 p-8 text-center text-slate-400">
        <p className="text-sm">No agent definition loaded for run &apos;{runId}&apos;.</p>
      </div>
    );
  }

  const handleCopy = () => {
    navigator.clipboard.writeText(JSON.stringify(agent, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const tools = agent.tools || [];
  const retrieval = agent.retrieval_config || {};
  const refusals = agent.refusal_boundaries || [];

  return (
    <div className="space-y-6">
      {/* Header Overview */}
      <div className="rounded-xl border border-navy-800 bg-navy-900/80 p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2">
            <span className="font-bold text-white text-base">{agent.name || "ForgeAI Autonomous Assistant"}</span>
            <span className="rounded bg-marine-500/20 px-2 py-0.5 text-xs font-mono font-bold text-marine-300 border border-marine-500/30">
              v{agent.version || "1.0.0"}
            </span>
          </div>
          <p className="text-xs text-slate-400 font-mono mt-0.5">ID: {agent.agent_id}</p>
        </div>

        <div className="flex items-center space-x-2.5">
          <button
            onClick={() => setShowJson(!showJson)}
            className="flex items-center space-x-1.5 rounded-lg border border-navy-700 bg-navy-800 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:text-white hover:border-marine-500 transition-all"
          >
            <FileJson className="h-3.5 w-3.5 text-marine-400" />
            <span>{showJson ? "Structured View" : "View Raw JSON"}</span>
          </button>
          <button
            onClick={handleCopy}
            className="flex items-center space-x-1.5 rounded-lg bg-marine-500 hover:bg-marine-400 px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition-all"
          >
            {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            <span>{copied ? "Copied" : "Copy JSON"}</span>
          </button>
        </div>
      </div>

      {showJson ? (
        <div className="rounded-xl border border-navy-800 bg-navy-950 p-5 font-mono text-xs text-slate-300 overflow-x-auto max-h-[600px]">
          <pre>{JSON.stringify(agent, null, 2)}</pre>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Column: System Prompt */}
          <div className="lg:col-span-2 space-y-6">
            <div className="rounded-xl border border-navy-800 bg-navy-900/80 p-5 shadow-sm space-y-3">
              <div className="flex items-center space-x-2 border-b border-navy-800 pb-3">
                <Terminal className="h-4 w-4 text-marine-400" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-white">Synthesized System Prompt</h3>
              </div>
              <div className="rounded-lg bg-navy-950 p-4 font-mono text-xs text-slate-200 whitespace-pre-wrap leading-relaxed border border-navy-800/80">
                {agent.system_prompt}
              </div>
            </div>

            {/* Approved Scope & Boundaries */}
            <div className="rounded-xl border border-navy-800 bg-navy-900/80 p-5 shadow-sm space-y-3">
              <div className="flex items-center space-x-2 border-b border-navy-800 pb-3">
                <Shield className="h-4 w-4 text-rose-400" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-white">Enforced Refusal Boundaries</h3>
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
                        className="rounded-md border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-xs font-medium text-rose-300"
                      >
                        🚫 {refusalText}
                      </span>
                    );
                  })
                ) : (
                  <span className="text-xs text-slate-400">None explicitly configured.</span>
                )}
              </div>
            </div>
          </div>

          {/* Right Column: Retrieval Config & Tools */}
          <div className="space-y-6">
            {/* Retrieval Parameters */}
            <div className="rounded-xl border border-navy-800 bg-navy-900/80 p-5 shadow-sm space-y-3">
              <div className="flex items-center space-x-2 border-b border-navy-800 pb-3">
                <Database className="h-4 w-4 text-marine-400" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-white">Retrieval Config</h3>
              </div>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between py-1 border-b border-navy-800">
                  <span className="text-slate-400">Chunk Size</span>
                  <span className="font-mono font-bold text-white">{retrieval.chunk_size || 500} chars</span>
                </div>
                <div className="flex justify-between py-1 border-b border-navy-800">
                  <span className="text-slate-400">Chunk Overlap</span>
                  <span className="font-mono font-bold text-white">{retrieval.chunk_overlap || 50} chars</span>
                </div>
                <div className="flex justify-between py-1 border-b border-navy-800">
                  <span className="text-slate-400">Retrieval Top-K</span>
                  <span className="font-mono font-bold text-marine-300">{retrieval.top_k || 5} chunks</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-400">BM25 / Hybrid Ratio</span>
                  <span className="font-mono font-bold text-white">1.0 : 0.0</span>
                </div>
              </div>
            </div>

            {/* Tool Registry Permissions */}
            <div className="rounded-xl border border-navy-800 bg-navy-900/80 p-5 shadow-sm space-y-3">
              <div className="flex items-center space-x-2 border-b border-navy-800 pb-3">
                <Wrench className="h-4 w-4 text-amber-400" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-white">Attached Safe Tools</h3>
              </div>
              <div className="space-y-2">
                {tools.length > 0 ? (
                  tools.map((tool: any, i: number) => (
                    <div
                      key={i}
                      className="rounded-lg bg-navy-950 p-2.5 border border-navy-800 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-bold text-marine-300">{tool.tool_name || tool.name}</span>
                        <span className="text-[10px] text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/20 font-mono">
                          APPROVED
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-400">{tool.description}</p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-400">Zero unnecessary tools attached (Strict Safety Guard enforced).</p>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
