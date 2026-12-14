"""Contract-first Pydantic v2 schemas and uniform APIError envelope."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ErrorDetail(BaseModel):
    """Machine- and human-readable error body."""

    code: str
    message: str
    details: Any = None


class APIErrorResponse(BaseModel):
    """Consistent error envelope returned for all 4xx/5xx responses."""

    error: ErrorDetail


class HealthResponse(BaseModel):
    """Service liveness and pgvector status."""

    status: Literal["ok"]
    database: Literal["connected"]
    pgvector_version: str


class DocumentSummary(BaseModel):
    """Indexed document metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    category: str
    law_reference: str
    effective_date: date
    source_url: str
    chunk_count: int
    content_hash: str
    updated_at: datetime


class EtlRunSummary(BaseModel):
    """ETL execution audit record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    started_at: datetime
    docs_processed: int
    docs_inserted: int
    docs_updated: int
    docs_skipped_unchanged: int
    chunks_indexed: int
    duration_ms: float
    status: str


class StatsResponse(BaseModel):
    """Corpus inventory and search observability KPIs."""

    total_documents: int
    total_chunks: int
    embedding_dim: int
    categories: list[str]
    total_queries: int
    avg_latency_ms: float
    last_etl_run: EtlRunSummary | None


class SearchHit(BaseModel):
    """Ranked regulatory chunk with exact citation and score breakdown."""

    chunk_id: int
    document_slug: str
    document_title: str
    category: str
    law_reference: str
    effective_date: date
    source_url: str
    section_title: str
    content: str
    excerpt: str
    matched_terms: list[str]
    rrf_score: float = Field(ge=0.0)
    semantic_score: float = Field(ge=0.0, le=1.0)
    lexical_score: float = Field(ge=0.0)


class SearchResponse(BaseModel):
    """Timed search response."""

    query: str
    mode: Literal["hybrid", "semantic", "lexical"]
    category: str | None
    total_hits: int
    latency_ms: float
    hits: list[SearchHit]
