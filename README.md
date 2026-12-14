# DocuLens — Pipeline ETL Idempotente + Buscador Híbrido (`tsvector` + `pgvector`)

[![CI](https://github.com/Locmat/doculens/actions/workflows/ci.yml/badge.svg)](https://github.com/Locmat/doculens/actions/workflows/ci.yml)

Plataforma de ingeniería de datos y recuperación de información construida sobre **PostgreSQL 16 (`pgvector` + `tsvector`)**, **FastAPI**, **SQLAlchemy 2.0** y **Next.js 14 (TypeScript + Tailwind CSS)**. Ingesta normativa laboral y digital chilena mediante un pipeline ETL idempotente con hashing **SHA-256** y combina búsqueda léxica en español y similitud coseno vectorial usando **Reciprocal Rank Fusion (RRF)** en una sola consulta SQL.

## Arquitectura

```text
+-------------------------------+       +----------------------------------------+
| Corpus JSON (10 normas)       | ----> | Pipeline ETL (app/etl.py)              |
| data/corpus/normativa_chile   |       |  - Validación de esquema y fechas      |
+-------------------------------+       |  - Chunking por encabezados (##)       |
                                        |  - Hash SHA-256 (omite sin cambios)    |
                                        |  - Embedder local 256-d L2 + tsvector  |
                                        +-------------------+--------------------+
                                                            |
                                                            v
+-------------------------------+       +----------------------------------------+
| Next.js 14 + Tailwind CSS     | <---> | PostgreSQL 16 + pgvector               |
|  - Proxy /api/v1/[...path]    |       |  - Índice GIN (search_vector spanish)  |
|  - Comparador Híbrido/Sem/Lex |       |  - Índice HNSW (embedding vector 256)  |
|  - Auditoría de corridas ETL  |       |  - Consulta CTE con RRF (k = 60)       |
+-------------------------------+       +----------------------------------------+
```

## Por qué búsqueda híbrida (demostración verificable)

Un motor léxico puro (`tsvector`) falla cuando el usuario usa sinónimos coloquiales ausentes en el texto legal. Por ejemplo, en el corpus oficial se habla de *"cotizaciones previsionales"* y *"obligaciones previsionales"*, no de *"imposiciones"*:

- Consulta `"imposiciones"` en modo **Léxico (`tsvector`)**: `0` resultados.
- Consulta `"contratista imposiciones impagas"` en modo **Semántico (`pgvector`)** o **Híbrido (`RRF`)**: recupera en los primeros lugares **D.L. 3.500 / Ley Bustos** y **Ley 20.123 de Subcontratación** con cita exacta de artículo y fuente oficial.

## Levantamiento rápido con Docker Compose

```bash
docker compose up --build
```

Servicios expuestos:
- **Interfaz Web (Next.js 14):** `http://localhost:3000`
- **API FastAPI + OpenAPI:** `http://localhost:8000/docs`
- **Healthcheck (`pgvector`):** `http://localhost:8000/health`

## Endpoints principales

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/health` | Estado de la API, PostgreSQL y versión de la extensión `vector` |
| `GET` | `/api/v1/stats` | Métricas de corpus, dimensión de embedding, latencia promedio y último ETL |
| `GET` | `/api/v1/documents` | Inventario de normas indexadas con hash SHA-256 y cantidad de chunks |
| `GET` | `/api/v1/etl/runs` | Historial auditable de corridas ETL |
| `POST` | `/api/v1/etl/run` | Ejecuta el pipeline ETL de forma idempotente |
| `GET` | `/api/v1/search?q=...&mode=hybrid\|semantic\|lexical&category=...` | Búsqueda híbrida RRF / semántica / léxica con trazabilidad de puntajes |

Todos los errores `4xx`/`5xx` siguen un contrato uniforme:
```json
{ "error": { "code": "VALIDATION_ERROR", "message": "...", "details": [...] } }
```

## Tests y CI sobre `pgvector/pgvector:pg16`

El flujo de GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) valida:
1. `ruff check .` y `pytest -v` contra una instancia real de **`pgvector/pgvector:pg16`** (unit tests de embeddings/chunking/hashing + integración de idempotencia ETL, recall semántico vs léxico y contratos de error).
2. `npx tsc --noEmit` y `npm run build` de Next.js 14.

Para correr los tests localmente con Docker Compose:

```bash
docker compose up -d --build
docker compose exec -T db psql -U doculens -d doculens -c "CREATE DATABASE doculens_test;"
docker compose exec -T -e DATABASE_URL="postgresql+psycopg://doculens:doculens@db:5432/doculens_test" -e TEST_DATABASE_URL="postgresql+psycopg://doculens:doculens@db:5432/doculens_test" api pytest -v
docker compose exec -T api ruff check .
```

## Autor

**Matías Ziade** — [GitHub](https://github.com/Locmat) · [LinkedIn](https://www.linkedin.com/in/matias-ziade-parada-469332401)
