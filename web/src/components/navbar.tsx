"use client";

import React, { useEffect, useState } from "react";
import { Anchor, ShieldCheck, Activity, RefreshCw } from "lucide-react";
import { fetchHealth, RunSummary } from "@/lib/api";

interface NavbarProps {
  runs: RunSummary[];
  selectedRunId: string;
  onSelectRun: (runId: string) => void;
  activeTab: string;
  onSelectTab: (tab: string) => void;
  onRefresh: () => void;
  isRefreshing: boolean;
}

export function Navbar({
  runs,
  selectedRunId,
  onSelectRun,
  activeTab,
  onSelectTab,
  onRefresh,
  isRefreshing,
}: NavbarProps) {
  const [isOnline, setIsOnline] = useState<boolean>(true);

  useEffect(() => {
    fetchHealth()
      .then((h) => setIsOnline(h.status === "online"))
      .catch(() => setIsOnline(false));
  }, []);

  const tabs = [
    { id: "dashboard", label: "Fleet History" },
    { id: "control", label: "Control Room" },
    { id: "groundability", label: "Groundability" },
    { id: "blueprint", label: "Agent Blueprint" },
    { id: "evaluation", label: "Evaluation Suite" },
    { id: "reports", label: "Quality Reports" },
    { id: "chat", label: "Live Bridge Chat" },
  ];

  return (
    <header className="sticky top-0 z-50 border-b border-navy-800 bg-navy-900/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        {/* Brand / Logo */}
        <div className="flex items-center space-x-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-800 border border-marine-500/30 text-marine-400 shadow-md">
            <Anchor className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold tracking-tight text-white text-lg">ForgeAI</span>
              <span className="rounded bg-marine-500/20 px-2 py-0.5 text-xs font-semibold text-marine-300 border border-marine-500/30">
                OceanAI Reviewer
              </span>
            </div>
            <p className="text-xs text-slate-400">The Agent That Builds Agents</p>
          </div>
        </div>

        {/* Run Selector & Health Pill */}
        <div className="flex items-center space-x-3">
          {/* Active Run Selector Dropdown */}
          <div className="flex items-center space-x-2">
            <label className="text-xs font-medium text-slate-400 hidden sm:inline">Active Run:</label>
            <select
              value={selectedRunId}
              onChange={(e) => onSelectRun(e.target.value)}
              className="rounded-md border border-navy-700 bg-navy-950 px-3 py-1.5 text-xs font-medium text-slate-200 focus:border-marine-500 focus:outline-none focus:ring-1 focus:ring-marine-500 max-w-[200px] truncate"
            >
              {runs.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {r.is_demo ? "★ " : ""}{r.title || r.run_id}
                </option>
              ))}
            </select>
          </div>

          {/* Refresh Button */}
          <button
            onClick={onRefresh}
            disabled={isRefreshing}
            className="flex items-center space-x-1 rounded-md border border-navy-700 bg-navy-800 px-2.5 py-1.5 text-xs text-slate-300 hover:border-marine-500 hover:text-white transition-colors disabled:opacity-50"
            title="Refresh run data"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
            <span className="hidden sm:inline">Sync</span>
          </button>

          {/* Backend Health Pill */}
          <div
            className={`flex items-center space-x-1.5 rounded-full px-2.5 py-1 text-xs font-medium border ${
              isOnline
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                : "border-rose-500/30 bg-rose-500/10 text-rose-400"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${isOnline ? "bg-emerald-400 animate-pulse" : "bg-rose-400"}`}
            />
            <span className="hidden md:inline">{isOnline ? "FastAPI Core Online" : "Backend Offline"}</span>
          </div>
        </div>
      </div>

      {/* Navigation Tabs Bar */}
      <div className="border-t border-navy-800/80 bg-navy-950/50 px-4 sm:px-6">
        <nav className="mx-auto flex max-w-7xl space-x-1 overflow-x-auto py-1">
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => onSelectTab(tab.id)}
                className={`whitespace-nowrap px-3.5 py-2 text-xs font-semibold rounded-md transition-all ${
                  isActive
                    ? "bg-marine-500/20 text-marine-300 border border-marine-500/40 shadow-sm"
                    : "text-slate-400 hover:text-slate-200 hover:bg-navy-800/60"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
