"""Hybrid PostgreSQL search combining tsvector (GIN) + pgvector (HNSW) via RRF."""

from __future__ import annotations

import re
import time
from typing import Literal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.embedder import embed_text, normalize_text, tokenize
from app.models import SearchLog
from app.schemas import SearchHit, SearchResponse

SearchMode = Literal["hybrid", "semantic", "lexical"]

_STOPWORDS_ES = frozenset({
    "de", "la", "el", "en", "y", "a", "los", "las", "del", "un", "una", "que",
    "si", "se", "por", "para", "con", "su", "sus", "al", "lo", "como", "es",
    "o", "cual", "cuales", "cuando", "donde", "pasa", "ocurre", "hay", "tiene",
})


def _extract_matched_terms(query: str, content: str) -> list[str]:
    """Return surface word forms from content that match meaningful query tokens."""
    query_tokens = {
        tok for tok in tokenize(query) if len(tok) >= 3 and tok not in _STOPWORDS_ES
    }
    if not query_tokens:
        return []

    terms: list[str] = []
    seen_folded: set[str] = set()
    for word in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\-]+", content):
        folded = normalize_text(word)
        matched = folded in query_tokens or (
            len(folded) >= 5
            and any(
                len(qt) >= 5 and (folded.startswith(qt) or qt.startswith(folded))
                for qt in query_tokens
            )
        )
        if matched and folded not in seen_folded:
            seen_folded.add(folded)
            terms.append(word)
            if len(terms) >= 8:
                break
    return terms


def _make_excerpt(content: str, matched_terms: list[str], max_chars: int = 260) -> str:
    clean = " ".join(content.split())
    if len(clean) <= max_chars:
        return clean

    lower = normalize_text(clean)
    anchor = -1
    for term in matched_terms:
        idx = lower.find(normalize_text(term))
        if idx != -1:
            anchor = idx
            break

    if anchor <= 60:
        return clean[: max_chars - 3].rstrip() + "..."

    start = max(0, anchor - 70)
    if start > 0:
        space_idx = clean.find(" ", start)
        if space_idx != -1 and space_idx < anchor:
            start = space_idx + 1
    snippet = clean[start : start + max_chars - 6].rstrip()
    prefix = "..." if start > 0 else ""
    suffix = "..." if start + max_chars - 6 < len(clean) else ""
    return f"{prefix}{snippet}{suffix}"


def search_chunks(
    db: Session,
    query: str,
    mode: SearchMode = "hybrid",
    category: str | None = None,
    limit: int = 8,
    min_semantic_score: float = 0.08,
) -> SearchResponse:
    """Run lexical, semantic, or Reciprocal Rank Fusion (RRF) search on PostgreSQL."""
    started = time.perf_counter()
    normalized_category = category.strip() if category and category.strip() else None
    category_clause = "AND d.category = :category" if normalized_category else ""
    query_vec = embed_text(query)
    vec_literal = "[" + ",".join(f"{v:.6f}" for v in query_vec) + "]"

    if mode == "lexical":
        sql = text(
            f"""
            SELECT
                c.id AS chunk_id,
                d.slug AS document_slug,
                d.title AS document_title,
                d.category,
                d.law_reference,
                d.effective_date,
                d.source_url,
                c.section_title,
                c.content,
                ts_rank_cd(
                    c.search_vector, websearch_to_tsquery('spanish', :query)
                ) AS lexical_score,
                GREATEST(
                    0.0, 1.0 - (c.embedding <=> CAST(:query_vec AS vector))
                ) AS semantic_score,
                ts_rank_cd(
                    c.search_vector, websearch_to_tsquery('spanish', :query)
                ) AS rrf_score
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.search_vector @@ websearch_to_tsquery('spanish', :query)
              {category_clause}
            ORDER BY lexical_score DESC, c.id ASC
            LIMIT :limit
            """
        )
    elif mode == "semantic":
        sql = text(
            f"""
            SELECT
                c.id AS chunk_id,
                d.slug AS document_slug,
                d.title AS document_title,
                d.category,
                d.law_reference,
                d.effective_date,
                d.source_url,
                c.section_title,
                c.content,
                0.0::float AS lexical_score,
                GREATEST(
                    0.0, 1.0 - (c.embedding <=> CAST(:query_vec AS vector))
                ) AS semantic_score,
                GREATEST(
                    0.0, 1.0 - (c.embedding <=> CAST(:query_vec AS vector))
                ) AS rrf_score
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE GREATEST(0.0, 1.0 - (c.embedding <=> CAST(:query_vec AS vector))) >= :min_sem
              {category_clause}
            ORDER BY (c.embedding <=> CAST(:query_vec AS vector)) ASC, c.id ASC
            LIMIT :limit
            """
        )
    else:
        sql = text(
            f"""
            WITH semantic_ranked AS (
                SELECT
                    c.id AS chunk_id,
                    GREATEST(
                        0.0, 1.0 - (c.embedding <=> CAST(:query_vec AS vector))
                    ) AS semantic_score,
                    ROW_NUMBER() OVER (
                        ORDER BY (c.embedding <=> CAST(:query_vec AS vector)) ASC, c.id ASC
                    ) AS sem_rank
                FROM document_chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE GREATEST(0.0, 1.0 - (c.embedding <=> CAST(:query_vec AS vector))) >= :min_sem
                  {category_clause}
                LIMIT 30
            ),
            lexical_ranked AS (
                SELECT
                    c.id AS chunk_id,
                    ts_rank_cd(
                        c.search_vector, websearch_to_tsquery('spanish', :query)
                    ) AS lexical_score,
                    ROW_NUMBER() OVER (
                        ORDER BY ts_rank_cd(
                            c.search_vector, websearch_to_tsquery('spanish', :query)
                        ) DESC,
                        c.id ASC
                    ) AS lex_rank
                FROM document_chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE c.search_vector @@ websearch_to_tsquery('spanish', :query)
                  {category_clause}
                LIMIT 30
            ),
            fused AS (
                SELECT
                    COALESCE(l.chunk_id, s.chunk_id) AS chunk_id,
                    COALESCE(l.lexical_score, 0.0) AS lexical_score,
                    s.semantic_score AS sem_score_opt,
                    COALESCE(1.0 / (60.0 + l.lex_rank), 0.0)
                      + COALESCE(1.0 / (60.0 + s.sem_rank), 0.0) AS rrf_score
                FROM lexical_ranked l
                FULL OUTER JOIN semantic_ranked s ON l.chunk_id = s.chunk_id
            )
            SELECT
                c.id AS chunk_id,
                d.slug AS document_slug,
                d.title AS document_title,
                d.category,
                d.law_reference,
                d.effective_date,
                d.source_url,
                c.section_title,
                c.content,
                f.lexical_score,
                COALESCE(
                    f.sem_score_opt,
                    GREATEST(0.0, 1.0 - (c.embedding <=> CAST(:query_vec AS vector)))
                ) AS semantic_score,
                f.rrf_score
            FROM fused f
            JOIN document_chunks c ON c.id = f.chunk_id
            JOIN documents d ON d.id = c.document_id
            ORDER BY f.rrf_score DESC, semantic_score DESC, c.id ASC
            LIMIT :limit
            """
        )

    params: dict[str, object] = {
        "query": query,
        "query_vec": vec_literal,
        "limit": limit,
        "min_sem": min_semantic_score,
    }
    if normalized_category:
        params["category"] = normalized_category

    rows = db.execute(sql, params).mappings().all()

    hits: list[SearchHit] = []
    for row in rows:
        matched = _extract_matched_terms(query, f"{row['section_title']} {row['content']}")
        hits.append(
            SearchHit(
                chunk_id=int(row["chunk_id"]),
                document_slug=str(row["document_slug"]),
                document_title=str(row["document_title"]),
                category=str(row["category"]),
                law_reference=str(row["law_reference"]),
                effective_date=row["effective_date"],
                source_url=str(row["source_url"]),
                section_title=str(row["section_title"]),
                content=str(row["content"]),
                excerpt=_make_excerpt(str(row["content"]), matched),
                matched_terms=matched,
                rrf_score=round(float(row["rrf_score"]), 5),
                semantic_score=round(min(1.0, max(0.0, float(row["semantic_score"]))), 4),
                lexical_score=round(float(row["lexical_score"]), 4),
            )
        )

    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
    db.add(
        SearchLog(
            query=query[:300],
            mode=mode,
            category=normalized_category,
            result_count=len(hits),
            latency_ms=latency_ms,
        )
    )
    db.commit()

    return SearchResponse(
        query=query,
        mode=mode,
        category=normalized_category,
        total_hits=len(hits),
        latency_ms=latency_ms,
        hits=hits,
    )
