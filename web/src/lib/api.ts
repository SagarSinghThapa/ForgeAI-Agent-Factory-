/**
 * Typed REST API client for communicating with the ForgeAI FastAPI backend.
 * Zero-mock policy: Every function connects directly to real backend endpoints.
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export interface RunSummary {
  run_id: string;
  title: string;
  brief_excerpt: string;
  created_at: string;
  status: "pending" | "running" | "completed" | "failed" | "cancelled" | "interrupted";
  dev_pass_rate: number | null;
  held_out_pass_rate: number | null;
  readiness_verdict: string | null;
  artifacts_count: number;
  is_demo: boolean;
  execution_mode?: string | null;
  provider?: string | null;
  model_name?: string | null;
  llm_calls_count?: number | null;
  retry_count?: number | null;
  llm_latency_ms?: number | null;
  token_usage?: Record<string, number | null> | null;
  fallback_used?: boolean | null;
}

export interface StageTelemetry {
  stage: string;
  stage_index: number;
  status: string;
  duration_ms: number;
  metrics?: Record<string, any>;
  error?: string | null;
}

export interface RunStatus {
  run_id: string;
  status: "pending" | "running" | "completed" | "failed" | "cancelled" | "interrupted";
  current_stage: string;
  stage_index: number;
  total_stages: number;
  stages: StageTelemetry[];
  error?: string | null;
  artifacts_count: number;
  can_resume?: boolean;
  dev_pass_rate?: number | null;
  held_out_pass_rate?: number | null;
  readiness_verdict?: string | null;
  execution_mode?: string | null;
  provider?: string | null;
  model_name?: string | null;
  llm_calls_count?: number | null;
  retry_count?: number | null;
  llm_latency_ms?: number | null;
  token_usage?: Record<string, number | null> | null;
  fallback_used?: boolean | null;
}

export interface ClarificationQuestion {
  question_id: string;
  question: string;
  rationale: string;
  default_answer: string;
  category: "scope" | "audience" | "tone" | "refusals" | "operational" | string;
}

export interface ClarificationAnswerPayload {
  question_id: string;
  question: string;
  answer: string;
  is_default: boolean;
  category?: string;
}

export interface ClarifyDraftFile {
  filename: string;
  size_bytes: number;
  sha256_hash: string;
}

export interface ClarifyDraftResponse {
  draft_id: string;
  created_at: string;
  expires_at: string;
  brief: string;
  model_provider: string;
  model_name: string;
  files: ClarifyDraftFile[];
  total_chunks: number;
  questions: ClarificationQuestion[];
  provider_status: string;
}

export interface KnowledgeDocument {
  doc_id: string;
  filename: string;
  doc_type: string;
  char_count: number;
  page_count?: number | null;
  row_count?: number | null;
  chunks_count: number;
  excerpt: string;
}

export interface KnowledgeChunk {
  chunk_id: string;
  doc_id: string;
  filename: string;
  doc_type: string;
  chunk_index: number;
  total_chunks: number;
  page_number?: number | null;
  row_number?: number | null;
  char_count: number;
  content: string;
}

export interface KnowledgeBaseResponse {
  run_id: string;
  total_docs: number;
  total_chunks: number;
  documents: KnowledgeDocument[];
  chunks: KnowledgeChunk[];
}

export interface Citation {
  doc_id: string;
  filename?: string | null;
  chunk_id?: string | null;
  page_number?: number | null;
  row_number?: number | null;
  excerpt: string;
  verified: boolean;
}

export interface ChatTurnResponse {
  response: string;
  citations: Citation[];
  refusal: boolean;
  refusal_reason?: string | null;
  latency_ms: number;
  tools_called: any[];
  grounded: boolean;
}

export interface GroundabilityTopic {
  topic: string;
  status: "supported" | "partially_supported" | "unsupported";
  confidence: number;
  evidence_count: number;
  top_evidence: string[];
}

export interface GroundabilityReport {
  overall_verdict: string;
  supported_count: number;
  partially_supported_count: number;
  unsupported_count: number;
  topics: GroundabilityTopic[];
}

const API_TOKEN_STORAGE_KEY = "forgeai_api_token";

export function getStoredApiToken(): string {
  if (typeof window === "undefined") return "";
  try {
    return window.sessionStorage.getItem(API_TOKEN_STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

export function setStoredApiToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    const trimmed = token.trim();
    if (trimmed) {
      window.sessionStorage.setItem(API_TOKEN_STORAGE_KEY, trimmed);
    } else {
      window.sessionStorage.removeItem(API_TOKEN_STORAGE_KEY);
    }
  } catch {}
}

function buildAuthHeaders(extra?: HeadersInit): Record<string, string> {
  const headers: Record<string, string> = {};
  if (extra && !Array.isArray(extra) && !(extra instanceof Headers)) {
    Object.assign(headers, extra);
  }
  const token = getStoredApiToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

// Helper wrapper around fetch
async function apiFetch<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;
  const response = await fetch(url, {
    ...options,
    headers: buildAuthHeaders(options?.headers),
  });

  if (!response.ok) {
    const errorBody = await response.text();
    let detail = errorBody;
    try {
      const parsed = JSON.parse(errorBody);
      detail = parsed.detail || errorBody;
    } catch {}
    throw new Error(`API Error [${response.status}]: ${detail}`);
  }

  return response.json() as Promise<T>;
}

export async function fetchHealth(): Promise<{ status: string; service: string }> {
  return apiFetch<{ status: string; service: string }>("/health");
}

export async function fetchRuns(): Promise<RunSummary[]> {
  return apiFetch<RunSummary[]>("/runs");
}

export async function fetchRunStatus(runId: string): Promise<RunStatus> {
  return apiFetch<RunStatus>(`/runs/${encodeURIComponent(runId)}`);
}

export async function clarifyRun(formData: FormData): Promise<ClarifyDraftResponse> {
  const url = `${API_BASE_URL}/runs/clarify`;
  const response = await fetch(url, {
    method: "POST",
    body: formData,
    headers: buildAuthHeaders(),
  });

  if (!response.ok) {
    const errorBody = await response.text();
    let detail = errorBody;
    try {
      const parsed = JSON.parse(errorBody);
      detail = parsed.detail || errorBody;
    } catch {}
    throw new Error(`Clarification Failed [${response.status}]: ${detail}`);
  }

  return response.json();
}

export async function createRun(formData: FormData): Promise<RunStatus> {
  const url = `${API_BASE_URL}/runs`;
  const response = await fetch(url, {
    method: "POST",
    body: formData,
    headers: buildAuthHeaders(),
  });

  if (!response.ok) {
    const errorBody = await response.text();
    let detail = errorBody;
    try {
      const parsed = JSON.parse(errorBody);
      detail = parsed.detail || errorBody;
    } catch {}
    throw new Error(`Run Creation Failed: ${detail}`);
  }

  return response.json();
}

export interface ChatMessageRecord {
  id?: number;
  run_id: string;
  conversation_id: string;
  sender: "user" | "assistant" | string;
  text: string;
  citations: Citation[];
  refusal: boolean;
  refusal_reason?: string | null;
  latency_ms: number;
  tools_called: any[];
  grounded: boolean;
  created_at: string;
}

export interface ChatHistoryResponse {
  run_id: string;
  conversation_id?: string | null;
  messages: ChatMessageRecord[];
}

export async function resumeRun(runId: string): Promise<RunStatus> {
  return apiFetch<RunStatus>(`/runs/${encodeURIComponent(runId)}/resume`, {
    method: "POST",
  });
}

export async function cancelRun(runId: string): Promise<RunStatus> {
  return apiFetch<RunStatus>(`/runs/${encodeURIComponent(runId)}/cancel`, {
    method: "POST",
  });
}

export async function fetchChatHistory(runId: string, conversationId?: string): Promise<ChatHistoryResponse> {
  const qs = conversationId ? `?conversation_id=${encodeURIComponent(conversationId)}` : "";
  return apiFetch<ChatHistoryResponse>(`/runs/${encodeURIComponent(runId)}/chat${qs}`);
}

export async function fetchManifest(runId: string): Promise<any> {
  return apiFetch<any>(`/runs/${encodeURIComponent(runId)}/manifest`);
}

export async function fetchGroundability(runId: string): Promise<any> {
  return apiFetch<any>(`/runs/${encodeURIComponent(runId)}/groundability`);
}

export async function fetchAgentDefinition(runId: string): Promise<any> {
  return apiFetch<any>(`/runs/${encodeURIComponent(runId)}/agent`);
}

export async function fetchEvaluation(runId: string): Promise<any> {
  return apiFetch<any>(`/runs/${encodeURIComponent(runId)}/evaluation`);
}

export async function fetchQualityReport(runId: string): Promise<{ quality_report?: any; markdown_report?: string; audit_memo?: string }> {
  return apiFetch<{ quality_report?: any; markdown_report?: string; audit_memo?: string }>(`/runs/${encodeURIComponent(runId)}/report`);
}

export async function fetchArtifacts(runId: string): Promise<any[]> {
  return apiFetch<any[]>(`/runs/${encodeURIComponent(runId)}/artifacts`);
}

export async function fetchKnowledgeBase(runId: string): Promise<KnowledgeBaseResponse> {
  return apiFetch<KnowledgeBaseResponse>(`/runs/${encodeURIComponent(runId)}/knowledge`);
}

export async function fetchOptimizationHistory(runId: string): Promise<any> {
  return apiFetch<any>(`/runs/${encodeURIComponent(runId)}/optimization`);
}

export async function sendChatMessage(runId: string, query: string, conversationId?: string): Promise<ChatTurnResponse> {
  return apiFetch<ChatTurnResponse>(`/runs/${encodeURIComponent(runId)}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ query, conversation_id: conversationId }),
  });
}
