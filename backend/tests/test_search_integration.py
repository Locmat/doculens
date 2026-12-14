"""Integration tests against real PostgreSQL 16 + pgvector."""

import json

from fastapi.testclient import TestClient

from app.etl import run_etl_pipeline


def test_health_reports_pgvector(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["pgvector_version"] != "unknown"


def test_etl_idempotency_and_hybrid_vs_lexical_recall(client: TestClient) -> None:
    # First ETL run inserts all 10 Chilean regulatory documents
    first_run = client.post("/api/v1/etl/run")
    assert first_run.status_code == 200
    run1 = first_run.json()
    assert run1["docs_processed"] == 10
    assert run1["docs_inserted"] == 10
    assert run1["docs_skipped_unchanged"] == 0
    assert run1["chunks_indexed"] >= 28

    # Second ETL run skips all 10 unchanged documents by SHA-256 hash
    second_run = client.post("/api/v1/etl/run")
    assert second_run.status_code == 200
    run2 = second_run.json()
    assert run2["docs_inserted"] == 0
    assert run2["docs_updated"] == 0
    assert run2["docs_skipped_unchanged"] == 10
    assert run2["chunks_indexed"] == 0

    stats = client.get("/api/v1/stats").json()
    assert stats["total_documents"] == 10
    assert stats["total_chunks"] == run1["chunks_indexed"]
    assert stats["embedding_dim"] == 256

    # Colloquial query "imposiciones" is absent verbatim in corpus, so lexical-only misses it...
    lex_res = client.get("/api/v1/search", params={"q": "imposiciones", "mode": "lexical"})
    assert lex_res.status_code == 200
    assert lex_res.json()["total_hits"] == 0

    # ...while semantic pgvector and hybrid RRF surface pension/subcontracting norms at the top!
    sem_res = client.get("/api/v1/search", params={"q": "imposiciones impagas", "mode": "semantic"})
    assert sem_res.status_code == 200
    sem_slugs = [h["document_slug"] for h in sem_res.json()["hits"]]
    assert "cotizaciones-previred-dl3500" in sem_slugs[:3]

    hyb_res = client.get(
        "/api/v1/search",
        params={"q": "contratista imposiciones impagas", "mode": "hybrid"},
    )
    assert hyb_res.status_code == 200
    hyb_data = hyb_res.json()
    assert hyb_data["total_hits"] >= 1
    assert hyb_data["hits"][0]["document_slug"] in {
        "ley-20123-subcontratacion",
        "certificacion-f30-1-dt",
        "cotizaciones-previred-dl3500",
    }


def test_category_filter_and_validation_error_contract(client: TestClient) -> None:
    client.post("/api/v1/etl/run")

    cat_res = client.get(
        "/api/v1/search",
        params={
            "q": "reporte incidente csirt",
            "mode": "hybrid",
            "category": "Ciberseguridad y Datos",
        },
    )
    assert cat_res.status_code == 200
    hits = cat_res.json()["hits"]
    assert len(hits) >= 1
    assert all(h["category"] == "Ciberseguridad y Datos" for h in hits)
    assert hits[0]["document_slug"] == "ley-21663-marco-ciberseguridad"

    # Contract-first uniform APIError envelope on validation failure
    bad_res = client.get("/api/v1/search", params={"q": "a"})
    assert bad_res.status_code == 422
    err = bad_res.json()
    assert err["error"]["code"] == "VALIDATION_ERROR"
    assert isinstance(err["error"]["message"], str)

    ws_res = client.get("/api/v1/search", params={"q": "   "})
    assert ws_res.status_code == 422

    docs_res = client.get("/api/v1/documents")
    assert docs_res.status_code == 200
    assert len(docs_res.json()) == 10

    runs_res = client.get("/api/v1/etl/runs")
    assert runs_res.status_code == 200
    assert len(runs_res.json()) >= 1


def test_etl_updates_modified_document_and_replaces_chunks(
    db_session, tmp_path
) -> None:
    corpus_file = tmp_path / "corpus.json"
    base_doc = {
        "slug": "norma-demo",
        "title": "Norma Demo",
        "category": "Cat",
        "law_reference": "Ley 1",
        "effective_date": "2024-01-01",
        "source_url": "https://www.bcn.cl/demo",
        "content": "## Sec 1\nTexto original.\n\n## Sec 2\nSegundo bloque.",
    }
    corpus_file.write_text(json.dumps([base_doc]), encoding="utf-8")

    r1 = run_etl_pipeline(db_session, corpus_file)
    assert r1.docs_inserted == 1
    assert r1.chunks_indexed == 2

    base_doc["content"] = "## Sec Unica\nTexto actualizado."
    corpus_file.write_text(json.dumps([base_doc]), encoding="utf-8")

    r2 = run_etl_pipeline(db_session, corpus_file)
    assert r2.docs_updated == 1
    assert r2.docs_inserted == 0
    assert r2.chunks_indexed == 1
