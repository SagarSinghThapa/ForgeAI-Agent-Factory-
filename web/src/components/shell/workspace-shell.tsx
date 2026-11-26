"use client";

import React from "react";
import {
  Plus,
  LayoutGrid,
  Database,
  CheckSquare,
  MessageSquare,
  FileBarChart2,
  Cpu,
  GitCompare,
  Activity,
  X,
  Sparkles,
} from "lucide-react";
import { RunSummary } from "@/lib/api";

export type WorkspaceView =
  | "new"
  | "clarify"
  | "review"
  | "progress"
  | "agents"
  | "knowledge"
  | "evals"
  | "playground"
  | "reports"
  | "blueprint"
  | "optimization";

interface WorkspaceShellProps {
  runs: RunSummary[];
  selectedRunId: string;
  activeView: WorkspaceView;
  isSidebarOpen: boolean;
  onCloseSidebar: () => void;
  onNewAgent: () => void;
  onSelectRun: (runId: string) => void;
  onSelectView: (view: WorkspaceView) => void;
  header: React.ReactNode;
  inspector: React.ReactNode;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{
  id: WorkspaceView;
  label: string;
  legacyAlias?: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: "agents", label: "My Agents", icon: LayoutGrid },
  { id: "progress", label: "Factory Build Progress", icon: Activity },
  { id: "knowledge", label: "Knowledge Base", icon: Database },
  { id: "evals", label: "Evaluations Overview", icon: CheckSquare },
  { id: "playground", label: "Agent Playground", icon: MessageSquare },
  { id: "reports", label: "Quality Reports", icon: FileBarChart2 },
  { id: "blueprint", label: "Agent Blueprint", icon: Cpu },
  { id: "optimization", label: "Optimization Diffs", icon: GitCompare },
];

export function WorkspaceShell({
  runs,
  selectedRunId,
  activeView,
  isSidebarOpen,
  onCloseSidebar,
  onNewAgent,
  onSelectRun,
  onSelectView,
  header,
  inspector,
  children,
}: WorkspaceShellProps) {
  const getReadinessDot = (r: RunSummary) => {
    if (r.status === "running") return "bg-[#5940FF] animate-pulse";
    if (r.status === "failed" || r.status === "cancelled") return "bg-[#EF4444]";
    if (r.readiness_verdict === "ready") return "bg-[#10B981]";
    return "bg-[#F59E0B]";
  };

  return (
    <div className="min-h-screen bg-[#131318] text-[#F5F5F7] flex">
      {/* Mobile Sidebar Backdrop */}
      {isSidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/70 lg:hidden"
          onClick={onCloseSidebar}
          aria-hidden="true"
        />
      )}

      {/* Persistent Left Sidebar (#000000 Orchestra Dark) */}
      <aside
        aria-label="Workspace Navigation"
        className={`fixed inset-y-0 left-0 z-50 w-[264px] bg-[#000000] border-r border-[#30313B] flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 shrink-0 ${
          isSidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand Header */}
        <div className="flex items-center justify-between px-4 h-14 border-b border-[#30313B]">
          <button
            type="button"
            onClick={onNewAgent}
            className="flex items-center space-x-2.5 text-left group"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#5940FF]/20 border border-[#5940FF]/50 text-[#C5C0FF]">
              <Sparkles className="h-4 w-4" />
            </span>
            <span className="block">
              <span className="font-display font-semibold text-sm text-[#F5F5F7] tracking-tight block">
                ForgeAI
              </span>
              <span className="font-mono text-[10px] text-[#A1A1B5] block">
                Agent Factory v1.1
              </span>
            </span>
          </button>

          <button
            type="button"
            onClick={onCloseSidebar}
            aria-label="Close navigation menu"
            className="lg:hidden rounded-md p-1 text-[#A1A1B5] hover:text-white hover:bg-[#202128]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* + New Agent CTA */}
        <div className="p-3">
          <button
            type="button"
            onClick={() => {
              onNewAgent();
              onCloseSidebar();
            }}
            className={`w-full flex items-center justify-center space-x-2 rounded-lg px-3.5 py-2.5 text-xs font-semibold transition-all shadow-sm ${
              activeView === "new" || activeView === "clarify" || activeView === "review"
                ? "bg-[#8270FF] text-white"
                : "bg-[#5940FF] hover:bg-[#8270FF] text-[#F5F5F7]"
            }`}
          >
            <Plus className="h-4 w-4" />
            <span>+ New Agent</span>
          </button>
        </div>

        {/* Workspace Views */}
        <nav aria-label="Workspace Sections" className="px-3 space-y-1">
          <p className="px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-[#A1A1B5]">
            Workspace
          </p>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeView === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectView(item.id);
                  onCloseSidebar();
                }}
                aria-current={isActive ? "page" : undefined}
                className={`w-full flex items-center space-x-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors ${
                  isActive
                    ? "bg-[#202128] text-[#F5F5F7] border border-[#30313B]"
                    : "text-[#A1A1B5] hover:text-[#F5F5F7] hover:bg-[#191A20] border border-transparent"
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${isActive ? "text-[#C5C0FF]" : "text-[#A1A1B5]"}`} />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Agent Run History */}
        <div className="mt-4 flex-1 min-h-0 flex flex-col border-t border-[#30313B]">
          <div className="flex items-center justify-between px-4 py-2.5">
            <span className="font-mono text-[10px] uppercase tracking-wider text-[#A1A1B5]">
              Agent Runs ({runs.length})
            </span>
          </div>

          <div className="flex-1 overflow-y-auto px-2.5 pb-4 space-y-1">
            {runs.map((run) => {
              const selected = run.run_id === selectedRunId;
              return (
                <button
                  key={run.run_id}
                  type="button"
                  onClick={() => {
                    onSelectRun(run.run_id);
                    onCloseSidebar();
                  }}
                  className={`w-full text-left rounded-lg px-2.5 py-2 transition-colors border ${
                    selected
                      ? "bg-[#202128] border-[#5940FF]/60 text-[#F5F5F7]"
                      : "border-transparent text-[#A1A1B5] hover:bg-[#191A20] hover:text-[#F5F5F7]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center space-x-2 min-w-0">
                      <span className={`h-2 w-2 rounded-full shrink-0 ${getReadinessDot(run)}`} />
                      <span className="text-xs font-medium truncate">
                        {run.title || run.run_id}
                      </span>
                    </div>
                    {run.held_out_pass_rate != null && (
                      <span className="font-mono text-[10px] text-[#A1A1B5] shrink-0">
                        {(run.held_out_pass_rate * 100).toFixed(0)}%
                      </span>
                    )}
                  </div>
                  <div className="mt-0.5 pl-4 flex items-center justify-between gap-1">
                    <span className="font-mono text-[10px] text-[#A1A1B5]/80 truncate">
                      {run.run_id}
                    </span>
                    {run.provider && (
                      <span className="font-mono text-[9px] uppercase text-[#C5C0FF]/80 shrink-0">
                        {run.provider}
                      </span>
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </aside>

      {/* Main Content + Docked Contextual Inspector */}
      <div className="flex-1 min-w-0 flex flex-col">
        {header}

        <div className="flex-1 min-h-0 flex">
          <main className="flex-1 min-w-0 px-4 py-6 sm:px-6 lg:px-8 max-w-6xl mx-auto w-full">
            {children}
          </main>
          {inspector}
        </div>
      </div>
    </div>
  );
}
