"use client";

import type { DocumentSummary, EtlRunSummary } from "@/types/api";

interface EtlAuditPanelProps {
  documents: DocumentSummary[];
  lastRun: EtlRunSummary | null;
  isRunningEtl: boolean;
  etlMessage: string | null;
  onRunEtl: () => void;
}

export function EtlAuditPanel({
  documents,
  lastRun,
  isRunningEtl,
  etlMessage,
  onRunEtl,
}: EtlAuditPanelProps) {
  return (
    <aside
      aria-label="Auditoría del pipeline ETL y corpus"
      className="space-y-4"
    >
      <div className="rounded-lg border border-border bg-surface p-5">
        <h2 className="text-sm font-semibold text-ink">
          Pipeline ETL Idempotente (SHA-256)
        </h2>
        <p className="mt-1 text-xs leading-relaxed text-ink-muted">
          Extrae el corpus normativo, divide por secciones, genera vectores de
          256 dimensiones e indexa <code>tsvector</code> + HNSW solo si cambió el
          hash del documento.
        </p>

        <button
          type="button"
          onClick={onRunEtl}
          disabled={isRunningEtl}
          className="mt-4 w-full rounded-md border border-brand bg-surface px-3 py-2 text-xs font-semibold text-brand-dark transition-colors hover:bg-teal-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isRunningEtl ? "Ejecutando ETL..." : "Ejecutar ETL Idempotente"}
        </button>

        {etlMessage ? (
          <p
            role="status"
            className="mt-3 rounded border border-teal-700/20 bg-teal-50 px-3 py-2 text-xs text-brand-dark"
          >
            {etlMessage}
          </p>
        ) : null}

        {lastRun ? (
          <dl className="mt-4 grid grid-cols-2 gap-2 border-t border-border pt-3 text-xs">
            <div>
              <dt className="text-ink-muted">Procesados</dt>
              <dd className="font-mono font-semibold text-ink">
                {lastRun.docs_processed}
              </dd>
            </div>
            <div>
              <dt className="text-ink-muted">Omitidos (hash)</dt>
              <dd className="font-mono font-semibold text-ink">
                {lastRun.docs_skipped_unchanged}
              </dd>
            </div>
            <div>
              <dt className="text-ink-muted">Insertados / Act.</dt>
              <dd className="font-mono font-semibold text-ink">
                {lastRun.docs_inserted} / {lastRun.docs_updated}
              </dd>
            </div>
            <div>
              <dt className="text-ink-muted">Duración</dt>
              <dd className="font-mono font-semibold text-ink">
                {lastRun.duration_ms.toFixed(1)} ms
              </dd>
            </div>
          </dl>
        ) : null}
      </div>

      <div className="rounded-lg border border-border bg-surface p-5">
        <h2 className="text-sm font-semibold text-ink">
          Corpus Cargado ({documents.length})
        </h2>
        <ul className="mt-3 divide-y divide-border text-xs">
          {documents.map((doc) => (
            <li key={doc.slug} className="py-2.5 first:pt-0 last:pb-0">
              <p className="font-medium text-ink">{doc.title}</p>
              <div className="mt-1 flex items-center justify-between text-ink-muted">
                <span>{doc.category}</span>
                <span className="font-mono">{doc.chunk_count} chunks</span>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
