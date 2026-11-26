"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface SafeMarkdownProps {
  content: string;
  className?: string;
}

/**
 * Renders persisted Markdown safely via React JSX without raw HTML or dangerouslySetInnerHTML.
 */
export function SafeMarkdown({ content, className = "" }: SafeMarkdownProps) {
  return (
    <div className={`forge-markdown text-sm leading-relaxed text-[#E4E1E9] ${className}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml={true}
        components={{
          h1: ({ children }) => (
            <h1 className="font-display text-xl font-semibold tracking-tight text-[#F5F5F7] mt-6 mb-3 pb-2 border-b border-[#30313B] first:mt-0">
              {children}
            </h1>
          ),
          h2: ({ children }) => (
            <h2 className="font-display text-lg font-semibold tracking-tight text-[#F5F5F7] mt-5 mb-2.5 pb-1.5 border-b border-[#30313B]/70 first:mt-0">
              {children}
            </h2>
          ),
          h3: ({ children }) => (
            <h3 className="font-display text-base font-semibold text-[#F5F5F7] mt-4 mb-2 first:mt-0">
              {children}
            </h3>
          ),
          h4: ({ children }) => (
            <h4 className="font-display text-sm font-semibold text-[#C5C0FF] mt-3 mb-1.5 first:mt-0">
              {children}
            </h4>
          ),
          p: ({ children }) => <p className="my-2.5 text-[#E4E1E9] leading-relaxed">{children}</p>,
          ul: ({ children }) => (
            <ul className="my-2.5 ml-5 list-disc space-y-1 text-[#E4E1E9] marker:text-[#8270FF]">
              {children}
            </ul>
          ),
          ol: ({ children }) => (
            <ol className="my-2.5 ml-5 list-decimal space-y-1 text-[#E4E1E9] marker:text-[#8270FF]">
              {children}
            </ol>
          ),
          li: ({ children }) => <li className="leading-relaxed">{children}</li>,
          blockquote: ({ children }) => (
            <blockquote className="my-3 border-l-2 border-[#5940FF] bg-[#191A20] pl-4 pr-3 py-2 rounded-r-md text-[#C5C0FF] italic">
              {children}
            </blockquote>
          ),
          strong: ({ children }) => (
            <strong className="font-semibold text-[#F5F5F7]">{children}</strong>
          ),
          em: ({ children }) => <em className="italic text-[#D4D2E0]">{children}</em>,
          a: ({ href, children }) => {
            const isSafe =
              typeof href === "string" &&
              (href.startsWith("https://") ||
                href.startsWith("http://") ||
                href.startsWith("/") ||
                href.startsWith("#"));
            if (!isSafe) {
              return <span className="text-[#A1A1B5]">{children}</span>;
            }
            return (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[#8270FF] hover:text-[#C5C0FF] underline underline-offset-2 transition-colors"
              >
                {children}
              </a>
            );
          },
          code: ({ className: codeClassName, children, ...props }) => {
            const isBlock = Boolean(codeClassName && codeClassName.startsWith("language-"));
            if (isBlock) {
              return (
                <code
                  className={`block font-mono text-xs text-[#E4E1E9] ${codeClassName || ""}`}
                  {...props}
                >
                  {children}
                </code>
              );
            }
            return (
              <code
                className="rounded bg-[#191A20] border border-[#30313B] px-1.5 py-0.5 font-mono text-xs text-[#C5C0FF]"
                {...props}
              >
                {children}
              </code>
            );
          },
          pre: ({ children }) => (
            <pre className="my-3 rounded-lg border border-[#30313B] bg-[#131318] p-3.5 font-mono text-xs text-[#E4E1E9] overflow-x-auto">
              {children}
            </pre>
          ),
          table: ({ children }) => (
            <div className="my-3 overflow-x-auto rounded-lg border border-[#30313B]">
              <table className="w-full border-collapse text-left text-xs">{children}</table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="bg-[#191A20] border-b border-[#30313B] font-mono text-[11px] uppercase tracking-wider text-[#A1A1B5]">
              {children}
            </thead>
          ),
          tbody: ({ children }) => (
            <tbody className="divide-y divide-[#30313B]/70 bg-[#131318]/60">{children}</tbody>
          ),
          tr: ({ children }) => <tr className="hover:bg-[#252630]/50 transition-colors">{children}</tr>,
          th: ({ children }) => <th className="px-3.5 py-2.5 font-semibold">{children}</th>,
          td: ({ children }) => (
            <td className="px-3.5 py-2.5 text-[#E4E1E9] tabular-nums">{children}</td>
          ),
          hr: () => <hr className="my-4 border-[#30313B]" />,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
