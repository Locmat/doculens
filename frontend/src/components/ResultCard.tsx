import type { SearchHit } from "@/types/api";

interface ResultCardProps {
  hit: SearchHit;
  rank: number;
}

function renderHighlightedText(text: string, terms: string[]) {
  if (!terms.length) {
    return text;
  }
  const escaped = terms
    .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
    .filter(Boolean);
  if (!escaped.length) {
    return text;
  }

  const regex = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(regex);
  const lowerTerms = new Set(terms.map((t) => t.toLowerCase()));

  return parts.map((part, idx) =>
    lowerTerms.has(part.toLowerCase()) ? (
      <mark key={idx} className="rounded bg-amber-200/80 px-0.5 text-ink">
        {part}
      </mark>
    ) : (
      <span key={idx}>{part}</span>
    )
  );
}

function toSafeHttpsUrl(raw: string): string | null {
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "https:" ? parsed.toString() : null;
  } catch {
    return null;
  }
}

export function ResultCard({ hit, rank }: ResultCardProps) {
  const safeExternalUrl = toSafeHttpsUrl(hit.source_url);

  return (
    <article className="rounded-lg border border-border bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex h-6 min-w-6 items-center justify-center rounded bg-surface-muted px-1.5 font-mono text-xs font-semibold text-ink">
            #{rank}
          </span>
          <span className="rounded border border-teal-700/20 bg-teal-50 px-2 py-0.5 text-xs font-medium text-brand-dark">
            {hit.category}
          </span>
          <span className="font-mono text-xs text-ink-muted">
            {hit.law_reference}
          </span>
        </div>

        <div className="flex flex-wrap gap-2 font-mono text-xs">
          <span className="rounded bg-surface-muted px-2 py-0.5 text-ink">
            RRF {hit.rrf_score.toFixed(4)}
          </span>
          <span className="rounded bg-surface-muted px-2 py-0.5 text-ink-muted">
            Sem {(hit.semantic_score * 100).toFixed(0)}%
          </span>
          <span className="rounded bg-surface-muted px-2 py-0.5 text-ink-muted">
            Lex {hit.lexical_score.toFixed(3)}
          </span>
        </div>
      </div>

      <h3 className="mt-3 text-base font-semibold text-ink">
        {hit.document_title}
      </h3>
      <p className="mt-0.5 text-xs font-medium text-brand-dark">
        Sección: {hit.section_title}
      </p>

      <p className="mt-3 text-sm leading-relaxed text-ink">
        {renderHighlightedText(hit.excerpt, hit.matched_terms)}
      </p>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs text-ink-muted">
        <span>Vigencia referencial: {hit.effective_date}</span>
        {safeExternalUrl ? (
          <a
            href={safeExternalUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="font-semibold text-brand hover:underline"
          >
            Ver fuente oficial (BCN / DT) &rarr;
          </a>
        ) : null}
      </div>
    </article>
  );
}
