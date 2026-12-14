"""Unit tests for ETL chunking, SHA-256 hashing, and deterministic semantic embeddings."""

import json
import math
from pathlib import Path

import pytest

from app.config import DEFAULT_CORPUS_PATH
from app.embedder import EMBEDDING_DIM, embed_text
from app.etl import compute_content_hash, load_corpus_records, split_into_section_chunks


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_embedder_unit_norm_and_synonym_alignment() -> None:
    q = embed_text("imposiciones impagas afp contratista")
    relevant = embed_text(
        "El empleador mantiene cotizaciones previsionales impagas en AFP y Previred."
    )
    unrelated = embed_text(
        "El CSIRT Nacional recibe reportes de incidentes de ransomware dentro de tres horas."
    )

    assert len(q) == EMBEDDING_DIM
    norm = math.sqrt(sum(v * v for v in q))
    assert abs(norm - 1.0) < 1e-4
    assert _cosine(q, relevant) > _cosine(q, unrelated)


def test_section_chunker_preserves_headings_and_splits_long_text() -> None:
    long_section = " ".join(f"palabra{i}" for i in range(210))
    markdown = f"## Primera Seccion\nTexto breve.\n\n## Segunda Seccion\n{long_section}"

    drafts = split_into_section_chunks(markdown, max_words=120)

    assert len(drafts) == 3
    assert drafts[0].section_title == "Primera Seccion"
    assert drafts[1].section_title == "Segunda Seccion"
    assert drafts[2].section_title == "Segunda Seccion"
    assert [d.chunk_index for d in drafts] == [0, 1, 2]

    # Small max_words must overlap cleanly instead of skipping words
    small_drafts = split_into_section_chunks(" ".join(f"w{i}" for i in range(95)), max_words=40)
    assert len(small_drafts) == 3
    assert "w30" in small_drafts[1].content
    assert "w60" in small_drafts[2].content


def test_corpus_loads_and_content_hash_is_deterministic() -> None:
    records = load_corpus_records(Path(DEFAULT_CORPUS_PATH))
    assert len(records) == 10

    h1 = compute_content_hash(records[0])
    h2 = compute_content_hash(dict(records[0]))
    assert h1 == h2
    assert len(h1) == 64


def test_load_corpus_rejects_none_and_duplicate_slugs(tmp_path: Path) -> None:
    bad_none = tmp_path / "bad_none.json"
    bad_none.write_text(
        json.dumps(
            [
                {
                    "slug": "doc-1",
                    "title": None,
                    "category": "Cat",
                    "law_reference": "Ref",
                    "effective_date": "2024-01-01",
                    "source_url": "https://www.bcn.cl/ley",
                    "content": "Texto",
                }
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="non-empty string"):
        load_corpus_records(bad_none)

    bad_dup = tmp_path / "bad_dup.json"
    sample = {
        "slug": "dup-slug",
        "title": "Titulo",
        "category": "Cat",
        "law_reference": "Ref",
        "effective_date": "2024-01-01",
        "source_url": "https://www.bcn.cl/ley",
        "content": "Texto",
    }
    bad_dup.write_text(json.dumps([sample, sample]), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate slug"):
        load_corpus_records(bad_dup)
