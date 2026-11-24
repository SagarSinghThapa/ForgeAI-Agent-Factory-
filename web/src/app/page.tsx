"use client";

import React, { useEffect, useState, useCallback } from "react";
import { Navbar } from "@/components/navbar";
import { RunHistoryTable } from "@/components/runs/run-history-table";
import { RunLauncher } from "@/components/runs/run-launcher";
import { PipelineProgress } from "@/components/runs/pipeline-progress";
import { GroundabilityViewer } from "@/components/groundability/groundability-viewer";
import { AgentDefinitionViewer } from "@/components/agent/agent-definition-viewer";
import { EvaluationMatrix } from "@/components/evaluation/evaluation-matrix";
import { QualityReportViewer } from "@/components/reports/quality-report-viewer";
import { AgentChatPane } from "@/components/chat/agent-chat-pane";

import {
  fetchRuns,
  fetchRunStatus,
  fetchGroundability,
  fetchAgentDefinition,
  fetchEvaluation,
  fetchQualityReport,
  resumeRun,
  RunSummary,
  RunStatus,
} from "@/lib/api";

export default function ReviewerDashboardPage() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>("demo_a_hr_policy");
  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [isLauncherOpen, setIsLauncherOpen] = useState<boolean>(false);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [isResuming, setIsResuming] = useState<boolean>(false);

  // Active run artifact states
  const [runStatus, setRunStatus] = useState<RunStatus | null>(null);
  const [groundabilityData, setGroundabilityData] = useState<any>(null);
  const [agentDef, setAgentDef] = useState<any>(null);
  const [evalData, setEvalData] = useState<any>(null);
  const [reportData, setReportData] = useState<any>(null);

  // Load runs directory
  const loadRuns = useCallback(async () => {
    setIsRefreshing(true);
    try {
      const runList = await fetchRuns();
      setRuns(runList);
      if (runList.length > 0 && !runList.some((r) => r.run_id === selectedRunId)) {
        setSelectedRunId(runList[0].run_id);
      }
    } catch (err) {
      console.error("Failed to load runs:", err);
    } finally {
      setIsRefreshing(false);
    }
  }, [selectedRunId]);

  // Load selected run details
  const loadRunDetails = useCallback(async (runId: string) => {
    if (!runId) return;
    try {
      // 1. Fetch status
      fetchRunStatus(runId)
        .then(setRunStatus)
        .catch(() => setRunStatus(null));

      // 2. Fetch groundability
      fetchGroundability(runId)
        .then(setGroundabilityData)
        .catch(() => setGroundabilityData(null));

      // 3. Fetch agent definition
      fetchAgentDefinition(runId)
        .then(setAgentDef)
        .catch(() => setAgentDef(null));

      // 4. Fetch evaluation data
      fetchEvaluation(runId)
        .then(setEvalData)
        .catch(() => setEvalData(null));

      // 5. Fetch quality report
      fetchQualityReport(runId)
        .then(setReportData)
        .catch(() => setReportData(null));
    } catch (err) {
      console.error(`Failed to load details for ${runId}:`, err);
    }
  }, []);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  useEffect(() => {
    if (selectedRunId) {
      loadRunDetails(selectedRunId);
    }
  }, [selectedRunId, loadRunDetails]);

  // Polling hook when active run is currently executing
  useEffect(() => {
    if (!runStatus || runStatus.status !== "running") return;

    const interval = setInterval(() => {
      fetchRunStatus(selectedRunId)
        .then((s) => {
          setRunStatus(s);
          if (s.status === "completed") {
            loadRunDetails(selectedRunId);
            loadRuns();
          }
        })
        .catch(console.error);
    }, 2000);

    return () => clearInterval(interval);
  }, [runStatus, selectedRunId, loadRunDetails, loadRuns]);

  const handleResume = async () => {
    if (!selectedRunId || isResuming) return;
    setIsResuming(true);
    try {
      const s = await resumeRun(selectedRunId);
      setRunStatus(s);
    } catch (err) {
      console.error("Resume failed:", err);
    } finally {
      setIsResuming(false);
    }
  };

  const handleRunCreated = (newRunId: string) => {
    setIsLauncherOpen(false);
    setSelectedRunId(newRunId);
    setActiveTab("control");
    loadRuns();
  };

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100 flex flex-col">
      {/* Top Navigation */}
      <Navbar
        runs={runs}
        selectedRunId={selectedRunId}
        onSelectRun={(id) => {
          setSelectedRunId(id);
          setIsLauncherOpen(false);
        }}
        activeTab={activeTab}
        onSelectTab={(tab) => {
          setActiveTab(tab);
          setIsLauncherOpen(false);
        }}
        onRefresh={() => {
          loadRuns();
          loadRunDetails(selectedRunId);
        }}
        isRefreshing={isRefreshing}
      />

      {/* Main View Area */}
      <main className="flex-1 mx-auto w-full max-w-7xl px-4 py-8 sm:px-6">
        {isLauncherOpen ? (
          <RunLauncher
            onRunCreated={handleRunCreated}
            onCancel={() => setIsLauncherOpen(false)}
          />
        ) : (
          <>
            {activeTab === "dashboard" && (
              <RunHistoryTable
                runs={runs}
                selectedRunId={selectedRunId}
                onSelectRun={(id) => {
                  setSelectedRunId(id);
                  setActiveTab("control");
                }}
                onLaunchNew={() => setIsLauncherOpen(true)}
              />
            )}

            {activeTab === "control" && (
              <PipelineProgress
                status={runStatus}
                onResume={handleResume}
                isResuming={isResuming}
              />
            )}

            {activeTab === "groundability" && (
              <GroundabilityViewer
                data={groundabilityData}
                runId={selectedRunId}
              />
            )}

            {activeTab === "blueprint" && (
              <AgentDefinitionViewer
                agent={agentDef}
                runId={selectedRunId}
              />
            )}

            {activeTab === "evaluation" && (
              <EvaluationMatrix
                evalData={evalData}
                runId={selectedRunId}
              />
            )}

            {activeTab === "reports" && (
              <QualityReportViewer
                reportData={reportData}
                runId={selectedRunId}
              />
            )}

            {activeTab === "chat" && (
              <AgentChatPane runId={selectedRunId} />
            )}
          </>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-navy-900 bg-navy-950 py-4 px-6 text-center text-xs text-slate-500">
        <p>
          ForgeAI — Autonomous Multi-Agent Factory Engine • OceanAI Recruitment Submission 2026 • Strict Zero-Mock Policy
        </p>
      </footer>
    </div>
  );
}
