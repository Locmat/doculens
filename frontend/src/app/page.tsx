"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { EtlAuditPanel } from "@/components/EtlAuditPanel";
import { MetricsBar } from "@/components/MetricsBar";
import { ResultCard } from "@/components/ResultCard";
import { SearchControls } from "@/components/SearchControls";
import {
  fetchDocuments,
  fetchStats,
  runSearch,
  triggerEtlRun,
} from "@/lib/api";
import type {
  DocumentSummary,
  SearchMode,
  SearchResponse,
  StatsResponse,
} from "@/types/api";

const INITIAL_QUERY = "¿Qué ocurre si un contratista deja imposiciones impagas?";

export default function HomePage() {
  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [query, setQuery] = useState(INITIAL_QUERY);
  const [mode, setMode] = useState<SearchMode>("hybrid");
  const [category, setCategory] = useState("");
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [isSearching, setIsSearching] = useState(false);
  const [isRunningEtl, setIsRunningEtl] = useState(false);
  const [etlMessage, setEtlMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const searchAbortRef = useRef<AbortController | null>(null);

  const loadMetadata = useCallback(async () => {
    const [statsData, docsData] = await Promise.all([
      fetchStats(),
      fetchDocuments(),
    ]);
    setStats(statsData);
    setDocuments(docsData);
  }, []);

  const executeSearch = useCallback(
    async (
      targetQuery: string,
      targetMode: SearchMode,
      targetCategory: string
    ) => {
      const cleaned = targetQuery.trim();
      if (cleaned.length < 2) return;
      searchAbortRef.current?.abort();
      const controller = new AbortController();
      searchAbortRef.current = controller;
      setIsSearching(true);
      setErrorMsg(null);
      try {
        const res = await runSearch(
          cleaned,
          targetMode,
          targetCategory,
          controller.signal
        );
        setSearchResult(res);
        const latestStats = await fetchStats();
        if (!controller.signal.aborted) {
          setStats(latestStats);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setErrorMsg(
          err instanceof Error ? err.message : "Error al ejecutar la búsqueda"
        );
      } finally {
        if (searchAbortRef.current === controller) {
          setIsSearching(false);
        }
      }
    },
    []
  );

  useEffect(() => {
    loadMetadata()
      .then(() => executeSearch(INITIAL_QUERY, "hybrid", ""))
      .catch((err) =>
        setErrorMsg(
          err instanceof Error ? err.message : "Error cargando el servicio"
        )
      );
  }, [loadMetadata, executeSearch]);

  async function handleModeChange(nextMode: SearchMode) {
    setMode(nextMode);
    if (query.trim().length >= 2) {
      await executeSearch(query, nextMode, category);
    }
  }

  async function handleCategoryChange(nextCategory: string) {
    setCategory(nextCategory);
    if (query.trim().length >= 2) {
      await executeSearch(query, mode, nextCategory);
    }
  }

  async function handleRunEtl() {
    setIsRunningEtl(true);
    setEtlMessage(null);
    setErrorMsg(null);
    try {
      const run = await triggerEtlRun();
      setEtlMessage(
        `ETL completado en ${run.duration_ms.toFixed(1)} ms: ${run.docs_processed} procesados, ${run.docs_inserted} insertados, ${run.docs_skipped_unchanged} sin cambios (SHA-256).`
      );
      await loadMetadata();
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Error al ejecutar el ETL"
      );
    } finally {
      setIsRunningEtl(false);
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="border-b border-border pb-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <p className="font-mono text-xs font-semibold uppercase tracking-widest text-brand">
              PostgreSQL 16 · pgvector HNSW · tsvector GIN · RRF
            </p>
            <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              DocuLens — Buscador Híbrido Normativo
            </h1>
          </div>
          <span className="rounded-md border border-border bg-surface px-3 py-1 font-mono text-xs text-ink-muted">
            Corpus: Normativa Laboral &amp; Digital (Chile)
          </span>
        </div>
        <p className="mt-2 max-w-3xl text-sm text-ink-muted">
          Pipeline ETL idempotente con trazabilidad de citas legales que combina
          recuperación léxica en español y similitud vectorial mediante{" "}
          <em>Reciprocal Rank Fusion</em>.
        </p>
      </header>

      <main className="mt-6 space-y-6">
        <MetricsBar
          stats={stats}
          lastSearchLatencyMs={searchResult?.latency_ms ?? null}
        />

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-8">
            <SearchControls
              query={query}
              mode={mode}
              category={category}
              categories={stats?.categories ?? []}
              isSearching={isSearching}
              onQueryChange={setQuery}
              onModeChange={handleModeChange}
              onCategoryChange={handleCategoryChange}
              onSubmit={(override) =>
                executeSearch(override ?? query, mode, category)
              }
            />

            {errorMsg ? (
              <div
                role="alert"
                className="rounded-lg border border-red-300 bg-red-50 p-4 text-sm text-red-900"
              >
                {errorMsg}
              </div>
            ) : null}

            <section aria-label="Resultados de búsqueda" className="space-y-3">
              <div className="flex items-center justify-between text-xs text-ink-muted">
                <span>
                  {searchResult
                    ? `${searchResult.total_hits} resultados en modo ${searchResult.mode} (${searchResult.latency_ms.toFixed(1)} ms)`
                    : "Ejecutando consulta inicial..."}
                </span>
              </div>

              {searchResult && searchResult.hits.length === 0 ? (
                <div
                  role="status"
                  className="rounded-lg border border-border bg-surface p-8 text-center"
                >
                  <h2 className="text-sm font-semibold text-ink">
                    Sin coincidencias exactas en modo {searchResult.mode}
                  </h2>
                  <p className="mt-1 text-xs text-ink-muted">
                    Prueba cambiar el motor a <strong>Híbrido (RRF)</strong> o{" "}
                    <strong>Semántico</strong> para recuperar sinónimos y
                    conceptos equivalentes con <code>pgvector</code>.
                  </p>
                </div>
              ) : null}

              {searchResult?.hits.map((hit, idx) => (
                <ResultCard key={hit.chunk_id} hit={hit} rank={idx + 1} />
              ))}
            </section>
          </div>

          <div className="lg:col-span-4">
            <EtlAuditPanel
              documents={documents}
              lastRun={stats?.last_etl_run ?? null}
              isRunningEtl={isRunningEtl}
              etlMessage={etlMessage}
              onRunEtl={handleRunEtl}
            />
          </div>
        </div>
      </main>
    </div>
  );
}
