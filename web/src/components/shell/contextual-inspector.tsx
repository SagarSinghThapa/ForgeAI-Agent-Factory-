"use client";

import React, { useEffect } from "react";
import { X } from "lucide-react";

export interface InspectorPayload {
  title: string;
  subtitle?: string;
  monoBadge?: string;
  content: React.ReactNode;
}

interface ContextualInspectorProps {
  inspector: InspectorPayload | null;
  onClose: () => void;
}

export function ContextualInspector({ inspector, onClose }: ContextualInspectorProps) {
  useEffect(() => {
    if (!inspector) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [inspector, onClose]);

  if (!inspector) return null;

  return (
    <>
      {/* Backdrop on < xl viewports */}
      <div
        className="fixed inset-0 z-40 bg-black/60 backdrop-blur-xs xl:hidden"
        onClick={onClose}
        aria-hidden="true"
      />

      <aside
        role="complementary"
        aria-label={inspector.title}
        className="animate-inspector-enter fixed right-0 top-0 bottom-0 z-50 w-full sm:w-[440px] xl:static xl:z-auto xl:w-[440px] xl:shrink-0 border-l border-[#30313B] bg-[#252630] flex flex-col shadow-2xl xl:shadow-none"
      >
        <div className="flex items-start justify-between gap-3 border-b border-[#30313B] px-5 py-4 bg-[#202128]">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-display text-sm font-semibold text-[#F5F5F7] truncate">
                {inspector.title}
              </h3>
              {inspector.monoBadge && (
                <span className="rounded bg-[#131318] border border-[#30313B] px-2 py-0.5 font-mono text-[11px] text-[#C5C0FF] truncate max-w-[220px]">
                  {inspector.monoBadge}
                </span>
              )}
            </div>
            {inspector.subtitle && (
              <p className="text-xs text-[#A1A1B5] mt-1">{inspector.subtitle}</p>
            )}
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close inspector"
            className="rounded-lg p-1.5 text-[#A1A1B5] hover:text-[#F5F5F7] hover:bg-[#30313B]/60 transition-colors shrink-0"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4 text-sm text-[#E4E1E9]">
          {inspector.content}
        </div>
      </aside>
    </>
  );
}
