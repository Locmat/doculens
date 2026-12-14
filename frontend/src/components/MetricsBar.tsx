import type { StatsResponse } from "@/types/api";

interface MetricsBarProps {
  stats: StatsResponse | null;
  lastSearchLatencyMs: number | null;
}

export function MetricsBar({ stats, lastSearchLatencyMs }: MetricsBarProps) {
  const items = [
    {
      label: "Normas indexadas",
      value: stats ? String(stats.total_documents) : "—",
      detail: stats ? `${stats.categories.length} categorías regulatorias` : "Cargando corpus",
    },
    {
      label: "Chunks vectorizados",
      value: stats ? String(stats.total_chunks) : "—",
      detail: stats ? `HNSW ${stats.embedding_dim}-d + GIN tsvector` : "PostgreSQL 16",
    },
    {
      label: "Latencia consulta",
      value:
        lastSearchLatencyMs !== null
          ? `${lastSearchLatencyMs.toFixed(1)} ms`
          : stats
            ? `${stats.avg_latency_ms.toFixed(1)} ms`
            : "—",
      detail:
        lastSearchLatencyMs !== null
          ? "Última búsqueda ejecutada"
          : `${stats?.total_queries ?? 0} búsquedas registradas`,
    },
    {
      label: "Último ETL",
      value: stats?.last_etl_run ? `${stats.last_etl_run.duration_ms.toFixed(0)} ms` : "—",
      detail: stats?.last_etl_run
        ? `${stats.last_etl_run.docs_inserted} ins · ${stats.last_etl_run.docs_skipped_unchanged} omitidas`
        : "Sin corridas registradas",
    },
  ];

  return (
    <section
      aria-label="Indicadores del corpus y motor de búsqueda"
      className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4"
    >
      {items.map((item) => (
        <div
          key={item.label}
          className="rounded-lg border border-border bg-surface p-4"
        >
          <p className="text-xs font-medium uppercase tracking-wider text-ink-muted">
            {item.label}
          </p>
          <p className="mt-1 font-mono text-2xl font-semibold text-ink">
            {item.value}
          </p>
          <p className="mt-1 text-xs text-ink-muted">{item.detail}</p>
        </div>
      ))}
    </section>
  );
}
