import type {
  DocumentSummary,
  EtlRunSummary,
  SearchMode,
  SearchResponse,
  StatsResponse,
} from "@/types/api";

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { cache: "no-store", ...init });
  let payload: unknown = null;
  try {
    payload = await res.json();
  } catch {
    payload = null;
  }
  if (!res.ok) {
    const apiMessage =
      typeof payload === "object" &&
      payload !== null &&
      "error" in payload &&
      typeof (payload as { error?: { message?: unknown } }).error?.message === "string"
        ? (payload as { error: { message: string } }).error.message
        : null;
    throw new Error(apiMessage || `Error HTTP ${res.status} al consultar DocuLens`);
  }
  return payload as T;
}

export function fetchStats(): Promise<StatsResponse> {
  return fetchJson<StatsResponse>("/api/v1/stats");
}

export function fetchDocuments(): Promise<DocumentSummary[]> {
  return fetchJson<DocumentSummary[]>("/api/v1/documents");
}

export function runSearch(
  query: string,
  mode: SearchMode,
  category: string,
  signal?: AbortSignal
): Promise<SearchResponse> {
  const params = new URLSearchParams({
    q: query,
    mode,
    limit: "8",
  });
  if (category) {
    params.set("category", category);
  }
  return fetchJson<SearchResponse>(`/api/v1/search?${params.toString()}`, {
    signal,
  });
}

export function triggerEtlRun(): Promise<EtlRunSummary> {
  return fetchJson<EtlRunSummary>("/api/v1/etl/run", { method: "POST" });
}
