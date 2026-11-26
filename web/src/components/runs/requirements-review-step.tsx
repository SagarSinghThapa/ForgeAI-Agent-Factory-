"use client";

import React, { useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  Cpu,
  FileText,
  Play,
  ShieldCheck,
  AlertCircle,
} from "lucide-react";
import {
  ClarificationAnswerPayload,
  ClarifyDraftResponse,
  createRun,
} from "@/lib/api";

interface RequirementsReviewStepProps {
  draft: ClarifyDraftResponse;
  customRunId: string;
  answers: ClarificationAnswerPayload[];
  onBackToClarify: () => void;
  onRunCreated: (newRunId: string) => void;
}

export function RequirementsReviewStep({
  draft,
  customRunId,
  answers,
  onBackToClarify,
  onRunCreated,
}: RequirementsReviewStepProps) {
  const [runIdInput, setRunIdInput] = useState<string>(customRunId);
  const [isLaunching, setIsLaunching] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleConfirmBuild = async () => {
    if (isLaunching) return;
    setIsLaunching(true);
    setErrorMsg(null);

    try {
      const formData = new FormData();
      formData.append("brief", draft.brief);
      if (runIdInput.trim()) {
        formData.append("run_id", runIdInput.trim());
      }
      formData.append("model_provider", draft.model_provider);
      formData.append("model_name", draft.model_name);
      formData.append("max_iterations", "3");
      formData.append("min_eval_cases", "20");
      formData.append("draft_id", draft.draft_id);
      formData.append("clarification_answers", JSON.stringify(answers));

      const res = await createRun(formData);
      onRunCreated(res.run_id);
    } catch (err: any) {
      setErrorMsg(err?.message || "Failed to confirm and start factory build.");
      setIsLaunching(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto py-4 space-y-6">
      <div className="flex items-start space-x-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#5940FF]/20 border border-[#5940FF]/40 text-[#C5C0FF] shrink-0">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <h2 className="font-display text-xl font-semibold text-[#F5F5F7]">
            Requirements Review & Build Confirmation
          </h2>
          <p className="text-xs text-[#A1A1B5] mt-0.5">
            Confirm your staged corpus, inference engine, and finalized clarification rules before
            launching the 9-stage autonomous factory pipeline.
          </p>
        </div>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 px-4 py-3 text-xs text-[#ffb4ab] flex items-start space-x-2"
        >
          <AlertCircle className="h-4 w-4 text-[#EF4444] shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Specification Summary Card */}
      <div className="rounded-xl border border-[#30313B] bg-[#202128] p-5 space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="confirm-run-id"
              className="block font-mono text-[11px] uppercase text-[#A1A1B5] mb-1"
            >
              Target Run Identifier (Optional)
            </label>
            <input
              id="confirm-run-id"
              type="text"
              placeholder="Auto-generated if blank"
              value={runIdInput}
              onChange={(e) => setRunIdInput(e.target.value)}
              className="w-full rounded-lg border border-[#30313B] bg-[#191A20] px-3 py-2 font-mono text-xs text-[#F5F5F7] focus:border-[#8270FF] focus:outline-none"
            />
          </div>

          <div>
            <span className="block font-mono text-[11px] uppercase text-[#A1A1B5] mb-1">
              Inference Provider & Limits
            </span>
            <div className="rounded-lg border border-[#30313B] bg-[#191A20] px-3 py-2 flex items-center justify-between text-xs">
              <span className="inline-flex items-center space-x-1.5 text-[#F5F5F7] font-mono truncate">
                <Cpu className="h-3.5 w-3.5 text-[#10B981] shrink-0" />
                <span className="truncate">
                  {draft.model_provider} · {draft.model_name}
                </span>
              </span>
            </div>
          </div>
        </div>

        {/* Brief */}
        <div>
          <span className="block font-mono text-[11px] uppercase text-[#A1A1B5] mb-1">
            Requirements Brief
          </span>
          <div className="rounded-lg border border-[#30313B] bg-[#131318] p-3 text-xs text-[#E4E1E9] leading-relaxed">
            {draft.brief}
          </div>
        </div>

        {/* Staged Corpus */}
        <div>
          <span className="block font-mono text-[11px] uppercase text-[#A1A1B5] mb-2">
            Staged Knowledge Corpus ({draft.files.length} files · {draft.total_chunks} chunks)
          </span>
          <div className="flex flex-wrap gap-2">
            {draft.files.map((f) => (
              <div
                key={f.filename}
                className="inline-flex items-center space-x-2 rounded-lg border border-[#30313B] bg-[#131318] px-3 py-1.5 text-xs"
              >
                <FileText className="h-3.5 w-3.5 text-[#C5C0FF]" />
                <span className="font-mono text-[#F5F5F7]">{f.filename}</span>
                <span className="font-mono text-[10px] text-[#A1A1B5]">
                  {(f.size_bytes / 1024).toFixed(1)} KB
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Clarification Commitments */}
        <div>
          <span className="block font-mono text-[11px] uppercase text-[#A1A1B5] mb-2">
            Confirmed Clarification Rules ({answers.length})
          </span>
          <div className="space-y-2">
            {answers.map((a) => (
              <div
                key={a.question_id}
                className="rounded-lg border border-[#30313B] bg-[#131318] p-3 text-xs space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-[#C5C0FF]">{a.question}</span>
                  <span className="font-mono text-[10px] text-[#10B981] shrink-0">
                    {a.is_default ? "DEFAULT" : "CUSTOM"}
                  </span>
                </div>
                <p className="text-[#F5F5F7] flex items-start space-x-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#10B981] shrink-0 mt-0.5" />
                  <span>{a.answer}</span>
                </p>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-[#30313B] bg-[#191A20] px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 font-mono text-[11px] text-[#A1A1B5]">
          <span>Optimizer Cap: max_iterations = 3 (with regression rollback)</span>
          <span>Eval Target: &gt;= 20 evidence-backed cases (25% held-out frozen)</span>
        </div>
      </div>

      {/* Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBackToClarify}
          disabled={isLaunching}
          className="inline-flex items-center space-x-1.5 rounded-lg border border-[#30313B] bg-transparent hover:bg-[#202128] px-4 py-2 text-xs font-medium text-[#F5F5F7] disabled:opacity-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Clarification</span>
        </button>

        <button
          type="button"
          onClick={handleConfirmBuild}
          disabled={isLaunching}
          className="inline-flex items-center space-x-2 rounded-lg bg-[#5940FF] hover:bg-[#8270FF] px-5 py-2.5 text-xs font-semibold text-[#F5F5F7] shadow-md transition-colors disabled:opacity-50"
        >
          <Play className={`h-3.5 w-3.5 ${isLaunching ? "animate-pulse" : ""}`} />
          <span>{isLaunching ? "Starting Factory Pipeline..." : "Confirm & Build Agent"}</span>
        </button>
      </div>
    </div>
  );
}
