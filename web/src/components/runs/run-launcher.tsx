"use client";

import React, { useState } from "react";
import {
  Upload,
  Cpu,
  ArrowUp,
  AlertCircle,
  FileText,
  X,
  Sparkles,
  Zap,
} from "lucide-react";
import { clarifyRun, createRun, ClarifyDraftResponse } from "@/lib/api";

interface RunLauncherProps {
  onClarifyReady: (draft: ClarifyDraftResponse, customRunId: string) => void;
  onRunCreated: (newRunId: string) => void;
  onCancel: () => void;
}

const ENGINE_OPTIONS = [
  {
    key: "nemotron::nvidia/nemotron-3.5-lightning-30b-a3b",
    provider: "nemotron",
    model: "nvidia/nemotron-3.5-lightning-30b-a3b",
    label: "NVIDIA Nemotron 3.5 Lightning (30B) — Hosted",
  },
  {
    key: "ollama::llama3.2:3b",
    provider: "ollama",
    model: "llama3.2:3b",
    label: "Ollama Local (llama3.2:3b)",
  },
  {
    key: "ollama::qwen2.5:3b",
    provider: "ollama",
    model: "qwen2.5:3b",
    label: "Ollama Local (qwen2.5:3b)",
  },
];

const STARTER_BRIEFS = [
  {
    label: "College Placement Policy",
    brief:
      "Build a College Placement Policy Assistant for university students answering questions on eligibility, minimum CGPA, active backlogs, internships, departmental approvals, PPOs, and offer procedures using only uploaded policy documents, citing sources and refusing unsupported salary guarantees.",
  },
  {
    label: "HR Leave & Conduct",
    brief:
      "Build an HR Policy Assistant for employees covering annual leave, sick leave, remote work eligibility, benefits reimbursement, and code of conduct using only uploaded handbook documents while refusing compensation or legal questions.",
  },
  {
    label: "Maritime Spares Procurement",
    brief:
      "Build a Maritime Spare Parts Procurement Assistant for vessel superintendents covering inventory lead times, critical spares, and vendor compliance strictly from uploaded marine SOPs while refusing weapon or tactical queries.",
  },
];

const ALLOWED_EXTENSIONS = [".txt", ".md", ".csv", ".pdf", ".json", ".yaml", ".yml", ".log", ".docx"];
const MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024;

export function RunLauncher({ onClarifyReady, onRunCreated, onCancel }: RunLauncherProps) {
  const [brief, setBrief] = useState<string>("");
  const [runId, setRunId] = useState<string>("");
  const [engineKey, setEngineKey] = useState<string>(ENGINE_OPTIONS[0].key);
  const [files, setFiles] = useState<File[]>([]);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [submitMode, setSubmitMode] = useState<"clarify" | "direct" | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const appendValidatedFiles = (incoming: File[]) => {
    setErrorMsg(null);
    const existingNames = new Set(files.map((f) => f.name.toLowerCase()));
    const accepted: File[] = [];

    for (const file of incoming) {
      const dotIdx = file.name.lastIndexOf(".");
      const ext = dotIdx >= 0 ? file.name.slice(dotIdx).toLowerCase() : "";
      if (!ALLOWED_EXTENSIONS.includes(ext)) {
        setErrorMsg(`Unsupported file format '${file.name}'. Allowed: ${ALLOWED_EXTENSIONS.join(", ")}`);
        return;
      }
      if (file.size === 0) {
        setErrorMsg(`File '${file.name}' is empty (0 bytes).`);
        return;
      }
      if (file.size > MAX_FILE_SIZE_BYTES) {
        setErrorMsg(`File '${file.name}' exceeds maximum size of 25 MB.`);
        return;
      }
      if (existingNames.has(file.name.toLowerCase())) {
        setErrorMsg(`Duplicate filename '${file.name}'. Each uploaded file must have a unique name.`);
        return;
      }
      existingNames.add(file.name.toLowerCase());
      accepted.push(file);
    }

    setFiles((prev) => [...prev, ...accepted]);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      appendValidatedFiles(Array.from(e.target.files));
      e.target.value = "";
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      appendValidatedFiles(Array.from(e.dataTransfer.files));
    }
  };

  const removeFile = (idx: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== idx));
    setErrorMsg(null);
  };

  const validateInputs = (): boolean => {
    if (!brief || brief.trim().length < 15) {
      setErrorMsg("Please describe your agent in at least 15 characters before continuing.");
      return false;
    }
    if (files.length === 0) {
      setErrorMsg("Attach at least one corpus document (.txt, .md, .csv, .pdf, .json, .yaml, .yml, .log, .docx).");
      return false;
    }
    return true;
  };

  const handleClarifySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isSubmitting || !validateInputs()) return;

    setIsSubmitting(true);
    setSubmitMode("clarify");
    setErrorMsg(null);

    try {
      const formData = new FormData();
      formData.append("brief", brief.trim());
      const selectedEngine = ENGINE_OPTIONS.find((opt) => opt.key === engineKey) || ENGINE_OPTIONS[0];
      formData.append("model_provider", selectedEngine.provider);
      formData.append("model_name", selectedEngine.model);
      for (const file of files) {
        formData.append("files", file);
      }

      const draft = await clarifyRun(formData);
      onClarifyReady(draft, runId.trim());
    } catch (err: any) {
      setErrorMsg(err?.message || "Failed to generate clarification questions.");
    } finally {
      setIsSubmitting(false);
      setSubmitMode(null);
    }
  };

  const handleDirectBuild = async () => {
    if (isSubmitting || !validateInputs()) return;

    setIsSubmitting(true);
    setSubmitMode("direct");
    setErrorMsg(null);

    try {
      const formData = new FormData();
      formData.append("brief", brief.trim());
      if (runId.trim()) {
        formData.append("run_id", runId.trim());
      }
      const selectedEngine = ENGINE_OPTIONS.find((opt) => opt.key === engineKey) || ENGINE_OPTIONS[0];
      formData.append("model_provider", selectedEngine.provider);
      formData.append("model_name", selectedEngine.model);
      formData.append("max_iterations", "3");
      formData.append("min_eval_cases", "20");
      for (const file of files) {
        formData.append("files", file);
      }

      const res = await createRun(formData);
      onRunCreated(res.run_id);
    } catch (err: any) {
      setErrorMsg(err?.message || "Failed to launch unattended factory build.");
    } finally {
      setIsSubmitting(false);
      setSubmitMode(null);
    }
  };

  const selectedEngine = ENGINE_OPTIONS.find((opt) => opt.key === engineKey) || ENGINE_OPTIONS[0];

  return (
    <div className="max-w-3xl mx-auto py-4 sm:py-8 space-y-6">
      {/* Conversational Header */}
      <div className="text-center space-y-2">
        <div className="inline-flex items-center space-x-2 rounded-full border border-[#30313B] bg-[#202128] px-3 py-1 text-xs text-[#C5C0FF]">
          <Sparkles className="h-3.5 w-3.5 text-[#5940FF]" />
          <span>ForgeAI Conversational Agent Builder</span>
        </div>
        <h1 className="font-display text-2xl sm:text-[28px] font-semibold text-[#F5F5F7] tracking-tight">
          What grounded agent should we build today?
        </h1>
        <p className="text-sm text-[#A1A1B5] max-w-xl mx-auto">
          Describe your agent brief and attach domain documents. ForgeAI stages your corpus, runs a
          targeted clarification check, and synthesizes an evaluated agent with held-out testing.
        </p>
      </div>

      {/* Starter Prompt Helpers */}
      <div className="flex flex-wrap items-center justify-center gap-2">
        {STARTER_BRIEFS.map((item) => (
          <button
            key={item.label}
            type="button"
            onClick={() => setBrief(item.brief)}
            className="rounded-full border border-[#30313B] bg-[#202128] hover:border-[#8270FF] px-3 py-1.5 text-xs text-[#A1A1B5] hover:text-[#F5F5F7] transition-colors"
          >
            Use brief: {item.label}
          </button>
        ))}
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 px-4 py-3 text-xs text-[#ffb4ab] flex items-start space-x-2.5"
        >
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-[#EF4444]" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Orchestra Conversational Composer */}
      <form
        onSubmit={handleClarifySubmit}
        onDragOver={(e) => e.preventDefault()}
        onDrop={handleDrop}
        className="rounded-2xl border border-[#30313B] bg-[#191A20] p-4 shadow-xl focus-within:border-[#8270FF] transition-colors space-y-4"
      >
        <div className="flex items-center justify-between gap-2 border-b border-[#30313B]/70 pb-3">
          <div className="flex items-center space-x-2 min-w-0 flex-1">
            <Cpu className="h-4 w-4 text-[#C5C0FF] shrink-0" />
            <label htmlFor="custom-run-id" className="sr-only">
              Optional Run ID
            </label>
            <input
              id="custom-run-id"
              type="text"
              placeholder="Optional run_id (e.g. college_placement_nemotron)"
              value={runId}
              onChange={(e) => setRunId(e.target.value)}
              className="w-full bg-transparent text-xs font-mono text-[#F5F5F7] placeholder-[#A1A1B5]/60 focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={onCancel}
            className="text-xs text-[#A1A1B5] hover:text-[#F5F5F7]"
          >
            Back to My Agents
          </button>
        </div>

        <div>
          <label htmlFor="agent-brief-input" className="sr-only">
            Agent Requirements Brief
          </label>
          <textarea
            id="agent-brief-input"
            rows={5}
            placeholder="Describe the agent's purpose, required source-grounding rules, target users, and refusal boundaries..."
            value={brief}
            onChange={(e) => setBrief(e.target.value)}
            className="w-full resize-none bg-transparent text-[15px] leading-relaxed text-[#F5F5F7] placeholder-[#A1A1B5] focus:outline-none"
          />
        </div>

        {/* Attached Corpus Chips */}
        {files.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-1">
            {files.map((f, i) => (
              <div
                key={`${f.name}-${i}`}
                className="inline-flex items-center space-x-2 rounded-lg border border-[#30313B] bg-[#202128] px-2.5 py-1.5 text-xs"
              >
                <FileText className="h-3.5 w-3.5 text-[#C5C0FF] shrink-0" />
                <span className="font-mono text-[#F5F5F7] max-w-[180px] truncate">{f.name}</span>
                <span className="font-mono text-[10px] text-[#A1A1B5]">
                  {(f.size / 1024).toFixed(1)} KB
                </span>
                <button
                  type="button"
                  onClick={() => removeFile(i)}
                  aria-label={`Remove ${f.name}`}
                  className="text-[#A1A1B5] hover:text-[#EF4444] transition-colors"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}

        {/* Composer Bottom Accessory Tray */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-[#30313B]">
          <div className="flex flex-wrap items-center gap-2">
            {/* File Attachment Trigger */}
            <label className="inline-flex items-center space-x-1.5 rounded-lg border border-[#30313B] bg-[#202128] hover:border-[#8270FF] px-3 py-1.5 text-xs font-medium text-[#F5F5F7] cursor-pointer transition-colors">
              <Upload className="h-3.5 w-3.5 text-[#C5C0FF]" />
              <span>Attach Corpus ({files.length})</span>
              <input
                type="file"
                multiple
                accept={ALLOWED_EXTENSIONS.join(",")}
                onChange={handleFileChange}
                className="sr-only"
              />
            </label>

            {/* Model Selector Pill */}
            <div className="inline-flex items-center space-x-2 rounded-full border border-[#30313B] bg-[#202128] px-3 py-1.5">
              <span className="h-2 w-2 rounded-full bg-[#10B981] shrink-0" />
              <label htmlFor="inference-engine-select" className="sr-only">
                Inference Engine
              </label>
              <select
                id="inference-engine-select"
                value={engineKey}
                onChange={(e) => setEngineKey(e.target.value)}
                className="bg-transparent text-xs font-medium text-[#F5F5F7] focus:outline-none max-w-[230px] sm:max-w-[300px]"
              >
                {ENGINE_OPTIONS.map((opt) => (
                  <option key={opt.key} value={opt.key} className="bg-[#202128] text-[#F5F5F7]">
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center space-x-2 ml-auto">
            <button
              type="button"
              onClick={handleDirectBuild}
              disabled={isSubmitting}
              className="inline-flex items-center space-x-1.5 rounded-lg border border-[#30313B] bg-transparent hover:bg-[#202128] px-3 py-2 text-xs font-medium text-[#A1A1B5] hover:text-[#F5F5F7] transition-colors disabled:opacity-50"
              title="Skip interactive clarification and run immediately with conservative defaults"
            >
              <Zap className="h-3.5 w-3.5" />
              <span>
                {submitMode === "direct" ? "Starting Build..." : "Quick Build"}
              </span>
            </button>

            <button
              type="submit"
              disabled={isSubmitting}
              aria-label="Continue to Clarification"
              className="inline-flex items-center space-x-2 rounded-full bg-[#5940FF] hover:bg-[#8270FF] px-4 py-2 text-xs font-semibold text-[#F5F5F7] transition-colors disabled:opacity-50 shadow-md"
            >
              <span>
                {submitMode === "clarify" ? "Analyzing Corpus..." : "Clarify & Plan"}
              </span>
              <ArrowUp className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </form>

      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-[#A1A1B5] px-1">
        <span>Supported: {ALLOWED_EXTENSIONS.join(" ")} · Max 25 MB/file</span>
        <span>Active Engine: {selectedEngine.provider} / {selectedEngine.model}</span>
      </div>
    </div>
  );
}
