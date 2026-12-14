"""Idempotent ETL pipeline: extract, validate, chunk by section, embed, and upsert."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.embedder import embed_text, tokenize
from app.models import Document, DocumentChunk, EtlRun


@dataclass(frozen=True)
class ChunkDraft:
    """Section-level chunk extracted from a regulatory document."""

    chunk_index: int
    section_title: str
    content: str
    token_count: int


def compute_content_hash(doc_record: dict[str, object]) -> str:
    """Compute stable SHA-256 hash across normalized metadata and body content."""
    canonical = json.dumps(
        {
            "slug": doc_record["slug"],
            "title": doc_record["title"],
            "category": doc_record["category"],
            "law_reference": doc_record["law_reference"],
            "effective_date": doc_record["effective_date"],
            "source_url": doc_record["source_url"],
            "content": doc_record["content"],
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def split_into_section_chunks(
    content: str,
    default_title: str = "Contenido Principal",
    max_words: int = 160,
) -> list[ChunkDraft]:
    """Split markdown-headed text into coherent chunks respecting '##' headings."""
    sections: list[tuple[str, str]] = []
    current_heading = default_title
    buffer: list[str] = []

    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            if buffer:
                body = "\n".join(buffer).strip()
                if body:
                    sections.append((current_heading, body))
                buffer = []
            current_heading = stripped[3:].strip() or default_title
        else:
            buffer.append(line)

    if buffer:
        body = "\n".join(buffer).strip()
        if body:
            sections.append((current_heading, body))

    drafts: list[ChunkDraft] = []
    chunk_idx = 0
    for heading, body in sections:
        words = body.split()
        if len(words) <= max_words:
            drafts.append(
                ChunkDraft(
                    chunk_index=chunk_idx,
                    section_title=heading,
                    content=body,
                    token_count=len(tokenize(body)),
                )
            )
            chunk_idx += 1
            continue

        # Split long sections with proportional overlap to preserve boundary context.
        overlap = min(25, max_words // 4)
        step = max(1, max_words - overlap)
        for start in range(0, len(words), step):
            slice_words = words[start : start + max_words]
            if not slice_words:
                break
            piece = " ".join(slice_words)
            drafts.append(
                ChunkDraft(
                    chunk_index=chunk_idx,
                    section_title=heading,
                    content=piece,
                    token_count=len(tokenize(piece)),
                )
            )
            chunk_idx += 1
            if start + max_words >= len(words):
                break

    return drafts


def load_corpus_records(corpus_path: Path) -> list[dict[str, str]]:
    """Load and validate raw JSON corpus records at the ingestion boundary."""
    if not corpus_path.is_file():
        raise FileNotFoundError(f"Corpus file not found: {corpus_path}")

    raw_data = json.loads(corpus_path.read_text(encoding="utf-8"))
    if not isinstance(raw_data, list):
        raise ValueError("Corpus JSON must be a list of document objects")

    required = {
        "slug",
        "title",
        "category",
        "law_reference",
        "effective_date",
        "source_url",
        "content",
    }
    validated: list[dict[str, str]] = []
    seen_slugs: set[str] = set()
    for idx, item in enumerate(raw_data):
        if not isinstance(item, dict):
            raise ValueError(f"Corpus item #{idx} must be an object")
        missing = required - set(item.keys())
        if missing:
            raise ValueError(f"Corpus item #{idx} missing required keys: {sorted(missing)}")
        record: dict[str, str] = {}
        for key in required:
            val = item[key]
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"Corpus item #{idx} field '{key}' must be a non-empty string")
            record[key] = val.strip()

        if record["slug"] in seen_slugs:
            raise ValueError(f"Duplicate slug '{record['slug']}' at corpus item #{idx}")
        seen_slugs.add(record["slug"])

        parsed_url = urlparse(record["source_url"])
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise ValueError(f"Corpus item #{idx} source_url must be a valid https URL")

        date.fromisoformat(record["effective_date"])
        validated.append(record)

    return validated


def run_etl_pipeline(db: Session, corpus_path: Path) -> EtlRun:
    """Execute idempotent ETL ingestion over the corpus and record an audit EtlRun."""
    started = time.perf_counter()
    records = load_corpus_records(corpus_path)

    inserted = 0
    updated = 0
    skipped = 0
    chunks_indexed = 0

    for rec in records:
        content_hash = compute_content_hash(rec)
        existing = db.scalar(select(Document).where(Document.slug == rec["slug"]))

        if existing is not None and existing.content_hash == content_hash:
            skipped += 1
            continue

        drafts = split_into_section_chunks(rec["content"], default_title=rec["title"])
        now = datetime.now(timezone.utc)

        if existing is None:
            doc = Document(
                slug=rec["slug"],
                title=rec["title"],
                category=rec["category"],
                law_reference=rec["law_reference"],
                effective_date=date.fromisoformat(rec["effective_date"]),
                source_url=rec["source_url"],
                content_hash=content_hash,
                chunk_count=len(drafts),
                updated_at=now,
            )
            db.add(doc)
            db.flush()
            inserted += 1
        else:
            doc = existing
            doc.title = rec["title"]
            doc.category = rec["category"]
            doc.law_reference = rec["law_reference"]
            doc.effective_date = date.fromisoformat(rec["effective_date"])
            doc.source_url = rec["source_url"]
            doc.content_hash = content_hash
            doc.chunk_count = len(drafts)
            doc.updated_at = now
            db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
            db.flush()
            updated += 1

        for draft in drafts:
            combined_text = f"{rec['title']} {draft.section_title} {draft.content}"
            vec = embed_text(combined_text)
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=draft.chunk_index,
                    section_title=draft.section_title,
                    content=draft.content,
                    token_count=draft.token_count,
                    search_vector=func.to_tsvector("spanish", combined_text),
                    embedding=vec,
                )
            )
            chunks_indexed += 1

    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    run = EtlRun(
        docs_processed=len(records),
        docs_inserted=inserted,
        docs_updated=updated,
        docs_skipped_unchanged=skipped,
        chunks_indexed=chunks_indexed,
        duration_ms=elapsed_ms,
        status="succeeded",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run
