"use client";

import React, { Suspense, useEffect, useState, useCallback } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Navbar } from "@/components/navbar";
import { WorkspaceShell, WorkspaceView } from "@/components/shell/workspace-shell";
import { ContextualInspector, InspectorPayload } from "@/components/shell/contextual-inspector";
import { RunHistoryTable } from "@/components/runs/run-history-table";
import { RunLauncher } from "@/components/runs/run-launcher";
import { ClarificationStep } from "@/components/runs/clarification-step";
import { RequirementsReviewStep } from "@/components/runs/requirements-review-step";
import { PipelineProgress } from "@/components/runs/pipeline-progress";
import { KnowledgeBaseViewer } from "@/components/knowledge/knowledge-base-viewer";
import { AgentDefinitionViewer } from "@/components/agent/agent-definition-viewer";
import { OptimizationViewer } from "@/components/agent/optimization-viewer";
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
  fetchKnowledgeBase,
  fetchOptimizationHistory,
  resumeRun,
  cancelRun,
  RunSummary,
  RunStatus,
  KnowledgeBaseResponse,
  ClarifyDraftResponse,
  ClarificationAnswerPayload,
} from "@/lib/api";

const DRAFT_STORAGE_KEY = "forgeai_active_clarification_draft";

const VIEW_ALIASES: Record<string, WorkspaceView> = {
  new: "new",
  clarify: "clarify",
  review: "review",
  progress: "progress",
  control: "progress",
  agents: "agents",
  dashboard: "agents",
  knowledge: "knowledge",
  groundability: "knowledge",
  evals: "evals",
  evaluation: "evals",
  playground: "playground",
  chat: "playground",
  reports: "reports",
  blueprint: "blueprint",
  optimization: "optimization",
};

function WorkspaceContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const paramView = searchParams.get("view") || "new";
  const paramRun = searchParams.get("run") || "";

  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>(paramRun || "demo_a_hr_policy");
  const [activeView, setActiveView] = useState<WorkspaceView>(VIEW_ALIASES[paramView] || "new");
  const [isSidebarOpen, setIsSidebarOpen] = useState<boolean>(false);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [isResuming, setIsResuming] = useState<boolean>(false);
  const [isCancelling, setIsCancelling] = useState<boolean>(false);
  const [runActionError, setRunActionError] = useState<string | null>(null);
  const [inspector, setInspector] = useState<InspectorPayload | null>(null);

  // Selected run artifact states
  const [runStatus, setRunStatus] = useState<RunStatus | null>(null);
  const [groundabilityData, setGroundabilityData] = useState<any>(null);
  const [knowledgeData, setKnowledgeData] = useState<KnowledgeBaseResponse | null>(null);
  const [agentDef, setAgentDef] = useState<any>(null);
  const [evalData, setEvalData] = useState<any>(null);
  const [reportData, setReportData] = useState<any>(null);
  const [optimizationData, setOptimizationData] = useState<any>(null);

  // Staged creation draft state (Screens 01-03)
  const [activeDraft, setActiveDraft] = useState<ClarifyDraftResponse | null>(null);
  const [draftCustomRunId, setDraftCustomRunId] = useState<string>("");
  const [draftAnswers, setDraftAnswers] = useState<ClarificationAnswerPayload[]>([]);

  // Restore non-secret draft metadata from sessionStorage on refresh
  useEffect(() => {
    try {
      const raw = window.sessionStorage.getItem(DRAFT_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed?.draft?.draft_id) {
          setActiveDraft(parsed.draft);
          setDraftCustomRunId(parsed.customRunId || "");
          setDraftAnswers(parsed.answers || []);
        }
      }
    } catch {}
  }, []);

  const persistDraftState = useCallback(
    (
      draft: ClarifyDraftResponse | null,
      customRunId: string,
      answers: ClarificationAnswerPayload[]
    ) => {
      try {
        if (!draft) {
          window.sessionStorage.removeItem(DRAFT_STORAGE_KEY);
        } else {
          window.sessionStorage.setItem(
            DRAFT_STORAGE_KEY,
            JSON.stringify({ draft, customRunId, answers })
          );
        }
      } catch {}
    },
    []
  );

  const navigateWorkspace = useCallback(
    (view: WorkspaceView, runId?: string) => {
      const targetRun = runId ?? selectedRunId;
      setActiveView(view);
      if (runId) setSelectedRunId(runId);
      setInspector(null);

      const nextParams = new URLSearchParams();
      nextParams.set("view", view);
      if (targetRun) nextParams.set("run", targetRun);
      router.replace(`/?${nextParams.toString()}`, { scroll: false });
    },
    [router, selectedRunId]
  );

  // Sync from URL changes (browser back/forward)
  useEffect(() => {
    const mapped = VIEW_ALIASES[paramView];
    if (mapped && mapped !== activeView) {
      setActiveView(mapped);
    }
    if (paramRun && paramRun !== selectedRunId) {
      setSelectedRunId(paramRun);
    }
  }, [paramView, paramRun, activeView, selectedRunId]);

  const loadRuns = useCallback(async () => {
    setIsRefreshing(true);
    try {
      const runList = await fetchRuns();
      setRuns(runList);
      setSelectedRunId((prev) => {
        if (runList.length > 0 && !runList.some((r) => r.run_id === prev)) {
          return runList[0].run_id;
        }
        return prev;
      });
    } catch (err) {
      console.error("Failed to load runs:", err);
    } finally {
      setIsRefreshing(false);
    }
  }, []);

  const loadRunDetails = useCallback(async (runId: string) => {
    if (!runId) return;
    setRunActionError(null);
    fetchRunStatus(runId).then(setRunStatus).catch(() => setRunStatus(null));
    fetchGroundability(runId).then(setGroundabilityData).catch(() => setGroundabilityData(null));
    fetchKnowledgeBase(runId).then(setKnowledgeData).catch(() => setKnowledgeData(null));
    fetchAgentDefinition(runId).then(setAgentDef).catch(() => setAgentDef(null));
    fetchEvaluation(runId).then(setEvalData).catch(() => setEvalData(null));
    fetchQualityReport(runId).then(setReportData).catch(() => setReportData(null));
    fetchOptimizationHistory(runId).then(setOptimizationData).catch(() => setOptimizationData(null));
  }, []);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  useEffect(() => {
    if (selectedRunId) {
      loadRunDetails(selectedRunId);
    }
  }, [selectedRunId, loadRunDetails]);

  // Live polling when run is executing
  useEffect(() => {
    if (!runStatus || runStatus.status !== "running") return;

    const interval = setInterval(() => {
      fetchRunStatus(selectedRunId)
        .then((s) => {
          setRunStatus(s);
          if (s.status === "completed" || s.status === "failed") {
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
    setRunActionError(null);
    try {
      const s = await resumeRun(selectedRunId);
      setRunStatus(s);
    } catch (err) {
      setRunActionError(
        err instanceof Error ? err.message : "Failed to resume run from checkpoint."
      );
    } finally {
      setIsResuming(false);
    }
  };

  const handleCancelRun = async () => {
    if (!selectedRunId || isCancelling) return;
    setIsCancelling(true);
    setRunActionError(null);
    try {
      const s = await cancelRun(selectedRunId);
      setRunStatus(s);
      loadRuns();
    } catch (err) {
      setRunActionError(
        err instanceof Error ? err.message : "Failed to cancel active run."
      );
    } finally {
      setIsCancelling(false);
    }
  };

  const handleClarifyReady = (draft: ClarifyDraftResponse, customRunId: string) => {
    setActiveDraft(draft);
    setDraftCustomRunId(customRunId);
    setDraftAnswers([]);
    persistDraftState(draft, customRunId, []);
    navigateWorkspace("clarify");
  };

  const handleRunCreated = (newRunId: string) => {
    setActiveDraft(null);
    setDraftCustomRunId("");
    setDraftAnswers([]);
    persistDraftState(null, "", []);
    loadRuns();
    navigateWorkspace("progress", newRunId);
  };

  return (
    <WorkspaceShell
      runs={runs}
      selectedRunId={selectedRunId}
      activeView={activeView}
      isSidebarOpen={isSidebarOpen}
      onCloseSidebar={() => setIsSidebarOpen(false)}
      onNewAgent={() => navigateWorkspace("new")}
      onSelectRun={(id) => {
        const nextView =
          activeView === "new" || activeView === "clarify" || activeView === "review"
            ? "progress"
            : activeView;
        navigateWorkspace(nextView, id);
      }}
      onSelectView={(v) => navigateWorkspace(v)}
      header={
        <Navbar
          runs={runs}
          selectedRunId={selectedRunId}
          selectedRunStatus={runStatus}
          onSelectRun={(id) => {
            const nextView =
              activeView === "new" || activeView === "clarify" || activeView === "review"
                ? "progress"
                : activeView;
            navigateWorkspace(nextView, id);
          }}
          onOpenSidebar={() => setIsSidebarOpen(true)}
          onRefresh={() => {
            loadRuns();
            loadRunDetails(selectedRunId);
          }}
          isRefreshing={isRefreshing}
        />
      }
      inspector={
        <ContextualInspector
          inspector={inspector}
          onClose={() => setInspector(null)}
        />
      }
    >
      <div key={activeView} className="animate-view-enter">
        {activeView === "new" && (
        <RunLauncher
          onClarifyReady={handleClarifyReady}
          onRunCreated={handleRunCreated}
          onCancel={() => navigateWorkspace("agents")}
        />
      )}

      {activeView === "clarify" &&
        (activeDraft ? (
          <ClarificationStep
            draft={activeDraft}
            initialAnswers={Object.fromEntries(
              draftAnswers.map((a) => [a.question_id, { answer: a.answer, is_default: a.is_default }])
            )}
            onBack={() => navigateWorkspace("new")}
            onContinueToReview={(answers) => {
              setDraftAnswers(answers);
              persistDraftState(activeDraft, draftCustomRunId, answers);
              navigateWorkspace("review");
            }}
          />
        ) : (
          <RunLauncher
            onClarifyReady={handleClarifyReady}
            onRunCreated={handleRunCreated}
            onCancel={() => navigateWorkspace("agents")}
          />
        ))}

      {activeView === "review" &&
        (activeDraft ? (
          <RequirementsReviewStep
            draft={activeDraft}
            customRunId={draftCustomRunId}
            answers={draftAnswers}
            onBackToClarify={() => navigateWorkspace("clarify")}
            onRunCreated={handleRunCreated}
          />
        ) : (
          <RunLauncher
            onClarifyReady={handleClarifyReady}
            onRunCreated={handleRunCreated}
            onCancel={() => navigateWorkspace("agents")}
          />
        ))}

      {activeView === "agents" && (
        <RunHistoryTable
          runs={runs}
          selectedRunId={selectedRunId}
          onSelectRun={(id) => navigateWorkspace("progress", id)}
          onOpenPlayground={(id) => navigateWorkspace("playground", id)}
          onLaunchNew={() => navigateWorkspace("new")}
        />
      )}

      {activeView === "progress" && (
        <PipelineProgress
          status={runStatus}
          onResume={handleResume}
          isResuming={isResuming}
          onCancel={handleCancelRun}
          isCancelling={isCancelling}
          actionError={runActionError}
        />
      )}

      {activeView === "knowledge" && (
        <KnowledgeBaseViewer
          knowledgeData={knowledgeData}
          groundabilityData={groundabilityData}
          runId={selectedRunId}
          onInspect={setInspector}
        />
      )}

      {activeView === "evals" && (
        <EvaluationMatrix
          evalData={evalData}
          runId={selectedRunId}
          onInspect={setInspector}
        />
      )}

      {activeView === "playground" && (
        <AgentChatPane runId={selectedRunId} onInspect={setInspector} />
      )}

      {activeView === "reports" && (
        <QualityReportViewer
          reportData={reportData}
          runId={selectedRunId}
          onInspect={setInspector}
        />
      )}

      {activeView === "blueprint" && (
        <AgentDefinitionViewer agent={agentDef} runId={selectedRunId} />
      )}

        {activeView === "optimization" && (
          <OptimizationViewer optimizationData={optimizationData} runId={selectedRunId} />
        )}
      </div>
    </WorkspaceShell>
  );
}

export default function ReviewerDashboardPage() {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div className="min-h-screen bg-[#131318] flex items-center justify-center text-sm text-[#A1A1B5]">
        Loading ForgeAI Workspace...
      </div>
    );
  }

  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#131318] flex items-center justify-center text-sm text-[#A1A1B5]">
          Loading ForgeAI Workspace...
        </div>
      }
    >
      <WorkspaceContent />
    </Suspense>
  );
}
