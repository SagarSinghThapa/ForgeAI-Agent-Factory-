"use client";

import React, { useState } from "react";
import { Database, FileText, ChevronRight, Layers } from "lucide-react";
import { KnowledgeBaseResponse, KnowledgeDocument } from "@/lib/api";
import { GroundabilityViewer } from "@/components/groundability/groundability-viewer";
import { InspectorPayload } from "@/components/shell/contextual-inspector";

interface KnowledgeBaseViewerProps {
  knowledgeData: KnowledgeBaseResponse | null;
  groundabilityData: any;
  runId: string;
  onInspect: (payload: InspectorPayload) => void;
}

export function KnowledgeBaseViewer({
  knowledgeData,
  groundabilityData,
  runId,
  onInspect,
}: KnowledgeBaseViewerProps) {
  const [subTab, setSubTab] = useState<"documents" | "feasibility">("documents");
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);

  const openDocumentInspector = (doc: KnowledgeDocument) => {
    setSelectedDocId(doc.doc_id);
    const docChunks = (knowledgeData?.chunks || []).filter((c) => c.doc_id === doc.doc_id);

    onInspect({
      title: doc.filename,
      subtitle: `${doc.doc_type.toUpperCase()} · ${doc.chunks_count} indexed chunks · ${doc.char_count} chars`,
      monoBadge: doc.doc_id,
      content: (
        <div className="space-y-4">
          <div className="rounded-lg border border-[#30313B] bg-[#191A20] p-3 text-xs space-y-1">
            <div className="flex justify-between">
              <span className="text-[#A1A1B5]">Source Filename</span>
              <span className="font-mono text-[#F5F5F7]">{doc.filename}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#A1A1B5]">Document ID</span>
              <span className="font-mono text-[#C5C0FF]">{doc.doc_id}</span>
            </div>
            {doc.page_count != null && (
              <div className="flex justify-between">
                <span className="text-[#A1A1B5]">Pages</span>
                <span className="font-mono text-[#F5F5F7]">{doc.page_count}</span>
              </div>
            )}
            {doc.row_count != null && (
              <div className="flex justify-between">
                <span className="text-[#A1A1B5]">Rows</span>
                <span className="font-mono text-[#F5F5F7]">{doc.row_count}</span>
              </div>
            )}
          </div>

          <div className="space-y-2.5">
            <h4 className="font-mono text-[11px] uppercase tracking-wider text-[#A1A1B5]">
              Indexed Chunks ({docChunks.length})
            </h4>
            {docChunks.map((chunk) => (
              <div
                key={chunk.chunk_id}
                className="rounded-lg border border-[#30313B] bg-[#131318] p-3 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-[11px] text-[#C5C0FF]">{chunk.chunk_id}</span>
                  <span className="font-mono text-[10px] text-[#A1A1B5]">
                    {chunk.page_number != null
                      ? `Page ${chunk.page_number}`
                      : chunk.row_number != null
                      ? `Row ${chunk.row_number}`
                      : `Chunk ${chunk.chunk_index + 1}/${chunk.total_chunks}`}{" "}
                    · {chunk.char_count} chars
                  </span>
                </div>
                <p className="text-xs text-[#E4E1E9] whitespace-pre-wrap leading-relaxed font-mono">
                  {chunk.content}
                </p>
              </div>
            ))}
          </div>
        </div>
      ),
    });
  };

  return (
    <div className="space-y-6">
      {/* Header + Sub-View Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#30313B] pb-4">
        <div>
          <h2 className="font-display text-lg font-semibold text-[#F5F5F7] flex items-center space-x-2">
            <Database className="h-5 w-5 text-[#C5C0FF]" />
            <span>Knowledge Base & Corpus Grounding</span>
          </h2>
          <p className="text-xs text-[#A1A1B5] mt-0.5">
            Inspect uploaded documents, BM25 chunk provenance, and topic feasibility for &apos;{runId}&apos;.
          </p>
        </div>

        <div className="inline-flex rounded-lg border border-[#30313B] bg-[#191A20] p-1">
          <button
            type="button"
            onClick={() => setSubTab("documents")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
              subTab === "documents"
                ? "bg-[#5940FF] text-white"
                : "text-[#A1A1B5] hover:text-[#F5F5F7]"
            }`}
          >
            Indexed Documents ({knowledgeData?.total_docs ?? 0})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("feasibility")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
              subTab === "feasibility"
                ? "bg-[#5940FF] text-white"
                : "text-[#A1A1B5] hover:text-[#F5F5F7]"
            }`}
          >
            Groundability Matrix
          </button>
        </div>
      </div>

      {subTab === "documents" ? (
        !knowledgeData ? (
          <div className="rounded-xl border border-[#30313B] bg-[#202128] p-8 text-center text-sm text-[#A1A1B5]">
            No knowledge index loaded for run &apos;{runId}&apos;.
          </div>
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4 flex items-center justify-between">
                <div>
                  <span className="font-mono text-[11px] uppercase text-[#A1A1B5]">
                    Indexed Documents
                  </span>
                  <div className="text-2xl font-semibold text-[#F5F5F7] mt-1">
                    {knowledgeData.total_docs}
                  </div>
                </div>
                <FileText className="h-5 w-5 text-[#C5C0FF]" />
              </div>
              <div className="rounded-xl border border-[#30313B] bg-[#202128] p-4 flex items-center justify-between">
                <div>
                  <span className="font-mono text-[11px] uppercase text-[#A1A1B5]">
                    Indexed Text Chunks
                  </span>
                  <div className="text-2xl font-semibold text-[#10B981] mt-1">
                    {knowledgeData.total_chunks}
                  </div>
                </div>
                <Layers className="h-5 w-5 text-[#10B981]" />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {knowledgeData.documents.map((doc) => {
                const isSelected = selectedDocId === doc.doc_id;
                return (
                  <button
                    key={doc.doc_id}
                    type="button"
                    onClick={() => openDocumentInspector(doc)}
                    className={`text-left rounded-xl border p-5 transition-colors space-y-3 ${
                      isSelected
                        ? "border-[#8270FF] bg-[#252630]"
                        : "border-[#30313B] bg-[#202128] hover:border-[#8270FF]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center space-x-2.5 min-w-0">
                        <FileText className="h-4 w-4 text-[#C5C0FF] shrink-0" />
                        <span className="font-semibold text-sm text-[#F5F5F7] truncate">
                          {doc.filename}
                        </span>
                      </div>
                      <span className="rounded bg-[#131318] border border-[#30313B] px-2 py-0.5 font-mono text-[10px] uppercase text-[#C5C0FF] shrink-0">
                        {doc.doc_type}
                      </span>
                    </div>

                    <p className="text-xs text-[#A1A1B5] line-clamp-2 leading-relaxed">
                      {doc.excerpt || "No preview text available."}
                    </p>

                    <div className="flex items-center justify-between pt-2 border-t border-[#30313B] font-mono text-[11px] text-[#A1A1B5]">
                      <span>
                        {doc.chunks_count} chunks · {doc.char_count} chars
                      </span>
                      <span className="inline-flex items-center space-x-1 text-[#C5C0FF]">
                        <span>Open Inspector</span>
                        <ChevronRight className="h-3.5 w-3.5" />
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )
      ) : (
        <GroundabilityViewer data={groundabilityData} runId={runId} />
      )}
    </div>
  );
}
