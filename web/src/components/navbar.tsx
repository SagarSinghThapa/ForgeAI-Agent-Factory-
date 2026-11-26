"use client";

import React, { useEffect, useState } from "react";
import { Menu, RefreshCw, ShieldAlert, CheckCircle2, KeyRound } from "lucide-react";
import {
  fetchHealth,
  getStoredApiToken,
  setStoredApiToken,
  RunStatus,
  RunSummary,
} from "@/lib/api";

interface NavbarProps {
  runs: RunSummary[];
  selectedRunId: string;
  selectedRunStatus: RunStatus | null;
  onSelectRun: (runId: string) => void;
  onOpenSidebar: () => void;
  onRefresh: () => void;
  isRefreshing: boolean;
}

export function Navbar({
  runs,
  selectedRunId,
  selectedRunStatus,
  onSelectRun,
  onOpenSidebar,
  onRefresh,
  isRefreshing,
}: NavbarProps) {
  const [isOnline, setIsOnline] = useState<boolean>(true);
  const [showTokenPrompt, setShowTokenPrompt] = useState<boolean>(false);
  const [tokenInput, setTokenInput] = useState<string>("");
  const [hasToken, setHasToken] = useState<boolean>(false);

  useEffect(() => {
    const existing = getStoredApiToken();
    setTokenInput(existing);
    setHasToken(Boolean(existing));
    fetchHealth()
      .then((h) => setIsOnline(h.status === "online"))
      .catch(() => setIsOnline(false));
  }, []);

  const handleSaveToken = (e: React.FormEvent) => {
    e.preventDefault();
    setStoredApiToken(tokenInput);
    setHasToken(Boolean(tokenInput.trim()));
    setShowTokenPrompt(false);
    onRefresh();
  };

  const selectedRunSummary = runs.find((r) => r.run_id === selectedRunId);
  const provider = selectedRunStatus?.provider || selectedRunSummary?.provider;
  const executionMode = selectedRunStatus?.execution_mode || selectedRunSummary?.execution_mode;
  const verdict = selectedRunStatus?.readiness_verdict || selectedRunSummary?.readiness_verdict;

  return (
    <header className="sticky top-0 z-30 border-b border-[#30313B] bg-[#131318]/95 backdrop-blur-md">
      <div className="flex h-14 items-center justify-between gap-3 px-4 sm:px-6">
        {/* Left: Mobile Sidebar Toggle + Selected Agent Context */}
        <div className="flex items-center space-x-3 min-w-0">
          <button
            type="button"
            onClick={onOpenSidebar}
            aria-label="Open navigation menu"
            className="lg:hidden rounded-lg border border-[#30313B] bg-[#202128] p-2 text-[#F5F5F7] hover:border-[#8270FF]"
          >
            <Menu className="h-4 w-4" />
          </button>

          <div className="flex items-center space-x-2 min-w-0">
            <label htmlFor="active-run-select" className="sr-only">
              Active Agent Run
            </label>
            <select
              id="active-run-select"
              value={selectedRunId}
              onChange={(e) => onSelectRun(e.target.value)}
              className="rounded-lg border border-[#30313B] bg-[#191A20] px-3 py-1.5 text-xs font-medium text-[#F5F5F7] focus:border-[#8270FF] focus:outline-none max-w-[180px] sm:max-w-[260px] truncate"
            >
              {runs.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {r.is_demo ? "★ " : ""}
                  {r.title || r.run_id}
                </option>
              ))}
            </select>

            {provider && (
              <span className="hidden md:inline-flex items-center space-x-1.5 rounded-full border border-[#30313B] bg-[#202128] px-2.5 py-1 font-mono text-[11px] text-[#C5C0FF]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#10B981]" />
                <span>{provider}</span>
                {executionMode && (
                  <span className="text-[#A1A1B5]">· {executionMode}</span>
                )}
              </span>
            )}

            {verdict && (
              <span
                className={`hidden xl:inline-flex items-center space-x-1 rounded-full px-2.5 py-1 text-[11px] font-medium border ${
                  verdict === "ready"
                    ? "border-[#10B981]/40 bg-[#10B981]/10 text-[#10B981]"
                    : "border-[#F59E0B]/40 bg-[#F59E0B]/10 text-[#F59E0B]"
                }`}
              >
                {verdict === "ready" ? (
                  <CheckCircle2 className="h-3 w-3" />
                ) : (
                  <ShieldAlert className="h-3 w-3" />
                )}
                <span>
                  {verdict === "ready" ? "Ready" : "Needs Human Review"}
                </span>
              </span>
            )}
          </div>
        </div>

        {/* Right: Access Token + Sync + Backend Health Pill */}
        <div className="flex items-center space-x-2.5 shrink-0 relative">
          <button
            type="button"
            onClick={() => setShowTokenPrompt((v) => !v)}
            className={`flex items-center space-x-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
              hasToken
                ? "border-[#10B981]/40 bg-[#10B981]/10 text-[#10B981]"
                : "border-[#30313B] bg-[#202128] text-[#A1A1B5] hover:border-[#8270FF] hover:text-[#F5F5F7]"
            }`}
            title="Configure optional Reviewer Access Token for protected deployments"
          >
            <KeyRound className="h-3.5 w-3.5" />
            <span className="hidden lg:inline">{hasToken ? "Token Set" : "Access Key"}</span>
          </button>

          {showTokenPrompt && (
            <form
              onSubmit={handleSaveToken}
              className="absolute right-0 top-12 z-50 w-72 rounded-xl border border-[#30313B] bg-[#202128] p-3.5 shadow-2xl space-y-2.5"
            >
              <label htmlFor="reviewer-token-input" className="block text-xs font-medium text-[#F5F5F7]">
                Reviewer Access Token (session only)
              </label>
              <input
                id="reviewer-token-input"
                type="password"
                placeholder="Enter FORGE_API_TOKEN..."
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                className="w-full rounded-lg border border-[#30313B] bg-[#191A20] px-2.5 py-1.5 text-xs font-mono text-[#F5F5F7] focus:border-[#8270FF] focus:outline-none"
              />
              <div className="flex justify-end space-x-2">
                <button
                  type="button"
                  onClick={() => {
                    setTokenInput("");
                    setStoredApiToken("");
                    setHasToken(false);
                    setShowTokenPrompt(false);
                  }}
                  className="text-xs text-[#A1A1B5] hover:text-[#F5F5F7]"
                >
                  Clear
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#5940FF] hover:bg-[#8270FF] px-3 py-1 text-xs font-semibold text-white"
                >
                  Apply
                </button>
              </div>
            </form>
          )}

          <button
            type="button"
            onClick={onRefresh}
            disabled={isRefreshing}
            className="flex items-center space-x-1.5 rounded-lg border border-[#30313B] bg-[#202128] px-2.5 py-1.5 text-xs font-medium text-[#F5F5F7] hover:border-[#8270FF] transition-colors disabled:opacity-50"
            title="Refresh run data"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
            <span className="hidden sm:inline">Sync</span>
          </button>

          <div
            className={`flex items-center space-x-1.5 rounded-full px-2.5 py-1 text-xs font-medium border ${
              isOnline
                ? "border-[#10B981]/30 bg-[#10B981]/10 text-[#10B981]"
                : "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#EF4444]"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${isOnline ? "bg-[#10B981]" : "bg-[#EF4444]"}`}
            />
            <span className="hidden md:inline">
              {isOnline ? "FastAPI Core Online" : "Backend Offline"}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
