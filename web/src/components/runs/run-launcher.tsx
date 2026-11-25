"use client";

import React, { useState } from "react";
import { Upload, Cpu, Play, CheckCircle2, AlertCircle, FileText, X } from "lucide-react";
import { createRun } from "@/lib/api";

interface RunLauncherProps {
  onRunCreated: (newRunId: string) => void;
  onCancel: () => void;
}

const ENGINE_OPTIONS = [
  {
    key: "nemotron::nvidia/nemotron-3.5-lightning-30b-a3b",
    provider: "nemotron",
    model: "nvidia/nemotron-3.5-lightning-30b-a3b",
    label: "NVIDIA Nemotron 3.5 Lightning (30B) — Hosted Inference",
  },
  {
    key: "ollama::llama3.2:3b",
    provider: "ollama",
    model: "llama3.2:3b",
    label: "Ollama Local (llama3.2:3b) — Local Dev",
  },
  {
    key: "ollama::qwen2.5:3b",
    provider: "ollama",
    model: "qwen2.5:3b",
    label: "Ollama Local (qwen2.5:3b) — Secondary Local Model",
  },
];

export function RunLauncher({ onRunCreated, onCancel }: RunLauncherProps) {
  const [brief, setBrief] = useState<string>("");
  const [runId, setRunId] = useState<string>("");
  const [engineKey, setEngineKey] = useState<string>(ENGINE_OPTIONS[0].key);
  const [files, setFiles] = useState<File[]>([]);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      const selected = Array.from(e.target.files);
      setFiles((prev) => [...prev, ...selected]);
    }
  };

  const removeFile = (idx: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!brief || brief.trim().length < 15) {
      setErrorMsg("Please provide a requirements brief of at least 15 characters.");
      return;
    }
    if (files.length === 0) {
      setErrorMsg("Please upload at least one corpus document (.txt, .md, .csv, etc.).");
      return;
    }

    setIsSubmitting(true);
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
      setErrorMsg(err.message || "Failed to launch run.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="rounded-xl border border-navy-800 bg-navy-900/90 p-6 shadow-xl max-w-3xl mx-auto">
      <div className="flex items-center justify-between border-b border-navy-800 pb-4 mb-6">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center space-x-2">
            <Cpu className="h-5 w-5 text-marine-400" />
            <span>Launch Unattended Agent Factory Run</span>
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Provide a previously unseen brief and document folder. ForgeAI will ingest, assess groundability, synthesize the agent, and evaluate held-out cases.
          </p>
        </div>
        <button
          onClick={onCancel}
          className="text-slate-400 hover:text-white p-1 rounded-md hover:bg-navy-800"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {errorMsg && (
        <div className="mb-5 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs text-rose-300 flex items-start space-x-2">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-400" />
          <span>{errorMsg}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-5">
        {/* Run ID (Optional) */}
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">
            Run Identifier <span className="text-slate-500 font-normal">(Optional, alphanumeric)</span>
          </label>
          <input
            type="text"
            placeholder="e.g. logistics_fleet_dispatcher"
            value={runId}
            onChange={(e) => setRunId(e.target.value)}
            className="w-full rounded-md border border-navy-700 bg-navy-950 px-3.5 py-2 text-xs text-white placeholder-slate-500 focus:border-marine-500 focus:outline-none focus:ring-1 focus:ring-marine-500 font-mono"
          />
        </div>

        {/* Requirements Brief */}
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">
            Requirements Brief <span className="text-rose-400">*</span>
          </label>
          <textarea
            rows={4}
            required
            placeholder="Build an autonomous customer support agent for maritime spare parts procurement. The agent must assist vessel superintendents in looking up inventory, verifying lead times, and quoting prices. Strictly refuse inquiries regarding military weapons or proprietary ship telemetry..."
            value={brief}
            onChange={(e) => setBrief(e.target.value)}
            className="w-full rounded-md border border-navy-700 bg-navy-950 p-3 text-xs text-white placeholder-slate-500 focus:border-marine-500 focus:outline-none focus:ring-1 focus:ring-marine-500"
          />
          <p className="text-[11px] text-slate-400 mt-1">One clear paragraph describing agent identity, tasks, and boundaries.</p>
        </div>

        {/* File Upload Zone */}
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">
            Corpus Documents <span className="text-rose-400">*</span>
          </label>
          <div className="rounded-lg border-2 border-dashed border-navy-700 bg-navy-950/60 p-5 text-center hover:border-marine-500/50 transition-colors">
            <Upload className="mx-auto h-8 w-8 text-marine-400 mb-2" />
            <p className="text-xs text-slate-300 font-medium">Click or drag documents to upload</p>
            <p className="text-[11px] text-slate-500 mt-0.5">Supports .txt, .md, .csv, .pdf, .json (Max 25MB each)</p>
            <input
              type="file"
              multiple
              onChange={handleFileChange}
              className="mt-3 block w-full text-xs text-slate-400 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-marine-500 file:text-white hover:file:bg-marine-400 cursor-pointer"
            />
          </div>

          {files.length > 0 && (
            <div className="mt-3 space-y-1.5 max-h-36 overflow-y-auto">
              {files.map((f, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between rounded bg-navy-800/80 px-3 py-1.5 text-xs text-slate-200 border border-navy-700"
                >
                  <div className="flex items-center space-x-2 truncate">
                    <FileText className="h-3.5 w-3.5 text-marine-400 shrink-0" />
                    <span className="truncate">{f.name}</span>
                    <span className="text-[10px] text-slate-400">({(f.size / 1024).toFixed(1)} KB)</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => removeFile(i)}
                    className="text-slate-400 hover:text-rose-400 ml-2"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Model Selection */}
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">Inference Engine</label>
          <select
            value={engineKey}
            onChange={(e) => setEngineKey(e.target.value)}
            className="w-full rounded-md border border-navy-700 bg-navy-950 px-3.5 py-2 text-xs text-white focus:border-marine-500 focus:outline-none"
          >
            {ENGINE_OPTIONS.map((opt) => (
              <option key={opt.key} value={opt.key}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center justify-end space-x-3 pt-3 border-t border-navy-800">
          <button
            type="button"
            onClick={onCancel}
            disabled={isSubmitting}
            className="rounded-md border border-navy-700 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-navy-800"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={isSubmitting}
            className="flex items-center space-x-2 rounded-md bg-marine-500 hover:bg-marine-400 px-5 py-2 text-xs font-bold text-white shadow-md transition-all disabled:opacity-50"
          >
            <Play className={`h-3.5 w-3.5 ${isSubmitting ? "animate-pulse" : ""}`} />
            <span>{isSubmitting ? "Dispatching Factory..." : "Start Agent Synthesis"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
