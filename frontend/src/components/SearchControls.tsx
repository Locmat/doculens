"use client";

import type { FormEvent } from "react";
import type { SearchMode } from "@/types/api";

const SAMPLE_QUERIES = [
  "¿Qué ocurre si un contratista deja imposiciones impagas?",
  "Plazo para reportar un ciberataque o ransomware al CSIRT",
  "Desconexión digital de 12 horas en teletrabajo",
  "Protocolo y plazo de denuncia por acoso laboral Ley Karin",
];

const MODE_OPTIONS: { value: SearchMode; label: string; hint: string }[] = [
  { value: "hybrid", label: "Híbrido (RRF)", hint: "tsvector + pgvector" },
  { value: "semantic", label: "Semántico", hint: "pgvector coseno" },
  { value: "lexical", label: "Léxico", hint: "PostgreSQL tsvector" },
];

interface SearchControlsProps {
  query: string;
  mode: SearchMode;
  category: string;
  categories: string[];
  isSearching: boolean;
  onQueryChange: (val: string) => void;
  onModeChange: (val: SearchMode) => void;
  onCategoryChange: (val: string) => void;
  onSubmit: (overrideQuery?: string) => void;
}

export function SearchControls({
  query,
  mode,
  category,
  categories,
  isSearching,
  onQueryChange,
  onModeChange,
  onCategoryChange,
  onSubmit,
}: SearchControlsProps) {
  function handleFormSubmit(e: FormEvent) {
    e.preventDefault();
    onSubmit();
  }

  return (
    <section
      aria-label="Controles de búsqueda normativa"
      className="rounded-lg border border-border bg-surface p-5"
    >
      <form onSubmit={handleFormSubmit} className="space-y-4">
        <div>
          <label
            htmlFor="doculens-query"
            className="block text-sm font-semibold text-ink"
          >
            Consulta en lenguaje natural o palabras clave
          </label>
          <div className="mt-2 flex flex-col gap-2 sm:flex-row">
            <input
              id="doculens-query"
              type="search"
              value={query}
              onChange={(e) => onQueryChange(e.target.value)}
              placeholder="Ej: ¿Qué pasa si un contratista tiene imposiciones impagas?"
              minLength={2}
              required
              className="flex-1 rounded-md border border-border bg-canvas px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-muted"
            />
            <button
              type="submit"
              disabled={isSearching || query.trim().length < 2}
              className="rounded-md bg-brand px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isSearching ? "Buscando..." : "Buscar citas"}
            </button>
          </div>
        </div>

        <div className="flex flex-col gap-4 border-t border-border pt-4 md:flex-row md:items-center md:justify-between">
          <fieldset className="flex flex-wrap items-center gap-2">
            <legend className="sr-only">Modo de recuperación</legend>
            <span className="mr-1 text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Motor:
            </span>
            {MODE_OPTIONS.map((opt) => {
              const active = mode === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onModeChange(opt.value)}
                  className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? "border-brand bg-brand text-white"
                      : "border-border bg-canvas text-ink hover:bg-surface-muted"
                  }`}
                >
                  {opt.label}{" "}
                  <span className={active ? "text-teal-100" : "text-ink-muted"}>
                    ({opt.hint})
                  </span>
                </button>
              );
            })}
          </fieldset>

          <div className="flex items-center gap-2">
            <label
              htmlFor="category-filter"
              className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
            >
              Categoría:
            </label>
            <select
              id="category-filter"
              value={category}
              onChange={(e) => onCategoryChange(e.target.value)}
              className="rounded-md border border-border bg-canvas px-3 py-1.5 text-xs font-medium text-ink"
            >
              <option value="">Todas las categorías</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-xs font-medium text-ink-muted">
            Pruebas rápidas:
          </span>
          {SAMPLE_QUERIES.map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => {
                onQueryChange(sample);
                onSubmit(sample);
              }}
              className="rounded border border-border bg-surface-muted px-2.5 py-1 text-left text-xs text-ink transition-colors hover:border-brand"
            >
              {sample}
            </button>
          ))}
        </div>
      </form>
    </section>
  );
}
