"""DocuLens FastAPI application with contract-first endpoints and uniform error envelope."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import desc, func, select, text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import SessionLocal, engine, get_db, init_db
from app.embedder import EMBEDDING_DIM
from app.etl import run_etl_pipeline
from app.models import Document, DocumentChunk, EtlRun, SearchLog
from app.schemas import (
    APIErrorResponse,
    DocumentSummary,
    ErrorDetail,
    EtlRunSummary,
    HealthResponse,
    SearchResponse,
    StatsResponse,
)
from app.search import search_chunks


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize pgvector schema and optionally seed corpus on first boot."""
    init_db(engine)
    runtime_settings = get_settings()
    if runtime_settings.auto_seed:
        with SessionLocal() as db:
            doc_count = db.scalar(select(func.count(Document.id))) or 0
            corpus = Path(runtime_settings.corpus_path)
            if doc_count == 0 and corpus.is_file():
                run_etl_pipeline(db, corpus)
    yield


app = FastAPI(
    title="DocuLens API",
    version="1.0.0",
    description="Regulatory ETL pipeline and PostgreSQL hybrid (tsvector + pgvector) search API",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    body = APIErrorResponse(
        error=ErrorDetail(
            code="VALIDATION_ERROR",
            message="Request parameters failed validation",
            details=jsonable_encoder(exc.errors()),
        )
    )
    return JSONResponse(status_code=422, content=body.model_dump())


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    body = APIErrorResponse(
        error=ErrorDetail(
            code="HTTP_ERROR",
            message=str(exc.detail),
        )
    )
    return JSONResponse(status_code=exc.status_code, content=body.model_dump())


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, __: Exception) -> JSONResponse:
    body = APIErrorResponse(
        error=ErrorDetail(
            code="INTERNAL_ERROR",
            message="An unexpected server error occurred",
        )
    )
    return JSONResponse(status_code=500, content=body.model_dump())


@app.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify PostgreSQL and pgvector extension connectivity."""
    version = db.scalar(
        text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
    )
    return HealthResponse(
        status="ok",
        database="connected",
        pgvector_version=str(version or "unknown"),
    )


@app.get("/api/v1/stats", response_model=StatsResponse)
def get_stats(db: Session = Depends(get_db)) -> StatsResponse:
    """Return corpus counts, category list, and search observability metrics."""
    total_documents = db.scalar(select(func.count(Document.id))) or 0
    total_chunks = db.scalar(select(func.count(DocumentChunk.id))) or 0
    categories = list(
        db.scalars(select(Document.category).distinct().order_by(Document.category)).all()
    )
    total_queries = db.scalar(select(func.count(SearchLog.id))) or 0
    avg_latency = db.scalar(select(func.avg(SearchLog.latency_ms))) or 0.0
    last_run = db.scalar(select(EtlRun).order_by(desc(EtlRun.id)).limit(1))

    return StatsResponse(
        total_documents=total_documents,
        total_chunks=total_chunks,
        embedding_dim=EMBEDDING_DIM,
        categories=categories,
        total_queries=total_queries,
        avg_latency_ms=round(float(avg_latency), 2),
        last_etl_run=EtlRunSummary.model_validate(last_run) if last_run else None,
    )


@app.get("/api/v1/documents", response_model=list[DocumentSummary])
def list_documents(db: Session = Depends(get_db)) -> list[DocumentSummary]:
    """List all indexed regulatory documents ordered by category and title."""
    docs = db.scalars(select(Document).order_by(Document.category, Document.title)).all()
    return [DocumentSummary.model_validate(d) for d in docs]


@app.get("/api/v1/etl/runs", response_model=list[EtlRunSummary])
def list_etl_runs(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[EtlRunSummary]:
    """Return recent ETL pipeline audit logs."""
    runs = db.scalars(select(EtlRun).order_by(desc(EtlRun.id)).limit(limit)).all()
    return [EtlRunSummary.model_validate(r) for r in runs]


@app.post("/api/v1/etl/run", response_model=EtlRunSummary)
def trigger_etl(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EtlRunSummary:
    """Execute idempotent ETL ingestion over the configured regulatory corpus."""
    corpus = Path(settings.corpus_path)
    if not corpus.is_file():
        raise HTTPException(status_code=404, detail="Configured corpus file is unavailable")
    run = run_etl_pipeline(db, corpus)
    return EtlRunSummary.model_validate(run)


@app.get("/api/v1/search", response_model=SearchResponse)
def search_documents(
    q: str = Query(min_length=2, max_length=300, description="Search query in Spanish"),
    mode: Literal["hybrid", "semantic", "lexical"] = Query(default="hybrid"),
    category: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=8, ge=1, le=20),
    db: Session = Depends(get_db),
) -> SearchResponse:
    """Search regulatory chunks using hybrid RRF, semantic pgvector, or lexical tsvector."""
    cleaned_q = q.strip()
    if len(cleaned_q) < 2:
        raise HTTPException(
            status_code=422,
            detail="Query parameter 'q' must contain at least 2 non-whitespace characters",
        )
    return search_chunks(db, query=cleaned_q, mode=mode, category=category, limit=limit)
