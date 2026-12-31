# AP Government Finance Intelligence - Final Execution Report

## 1. Executive summary

This initiative hardened the existing AP Government Finance Intelligence platform. The work preserved the existing Finance chatbot, SQL retrieval, Weaviate/BM25/hybrid retrieval, Gemini generation, document citations and HTML/Streamlit interfaces.

The result is suitable for local demonstration and further controlled verification, but it is not production or formal Phase 3 accepted:

- Phase 1: completed historical work.
- Phase 2: completed historical work.
- Phase 3: formally `NOT_COMPLETE`; 88 unique human-review candidates remain pending.
- Agriculture Intelligence: retained as a partial capability; no extensive separate implementation was added.
- Production deployment: not performed.
- Live benchmark acceptance: not claimed.

## 2. Initial Git baseline

Initial branch and repository state:

- Branch: `main`
- Tracking: `origin/main`
- Recent history included the project cleanup and Phase 4 end-to-end validation commits.
- Existing worktree was already dirty:
  - 14 tracked application/audit/test files were modified.
  - Numerous extraction, OCR, Phase 3, audit and evaluation files were untracked.
- Existing unrelated changes were preserved.
- No commit, push, merge or public deployment was performed.

Repository access for GitHub CLI was not authenticated, so PR and issue inspection could not be completed. GitHub CLI reported that `gh auth login` or `GH_TOKEN` was required.

## 3. Actual repository architecture

Primary runtime path:

1. FastAPI entry point: [app/main.py](app/main.py)
2. Request pipeline: [app/core/query_pipeline.py](app/core/query_pipeline.py)
3. Query routing: [app/search/query_router.py](app/search/query_router.py)
4. Unified retrieval: [app/search/engine.py](app/search/engine.py)
5. Deterministic SQL: [app/search/sql_engine.py](app/search/sql_engine.py)
6. Hybrid retrieval: [app/search/hybrid_search.py](app/search/hybrid_search.py)
7. BM25: [app/search/bm25_search.py](app/search/bm25_search.py)
8. Dense retrieval: [app/search/vector_search.py](app/search/vector_search.py)
9. Optional reranking: [app/search/reranker.py](app/search/reranker.py)
10. Grounded generation: [app/core/llm_engine.py](app/core/llm_engine.py)
11. PostgreSQL metadata/data: [app/db/models.py](app/db/models.py)
12. Weaviate collection: `GovIntelDocument`
13. Primary browser frontend: [app/ui/index.html](app/ui/index.html)
14. Secondary Streamlit frontend: [app/ui/streamlit_app.py](app/ui/streamlit_app.py)

The HTML interface is the primary browser UI because FastAPI serves [app/ui/index.html](app/ui/index.html) from `/` and `/ui`. Streamlit remains maintained as a secondary dashboard.

## 4. Files changed

The main implementation changes were made to:

- [app/core/config.py](app/core/config.py)
- [app/core/weaviate_client.py](app/core/weaviate_client.py)
- [app/db/session.py](app/db/session.py)
- [app/db/init_db.py](app/db/init_db.py)
- [app/main.py](app/main.py)
- [app/search/hybrid_search.py](app/search/hybrid_search.py)
- [app/search/vector_search.py](app/search/vector_search.py)
- [app/search/bm25_search.py](app/search/bm25_search.py)
- [app/search/postgres_search.py](app/search/postgres_search.py)
- [app/ingestion/downloader.py](app/ingestion/downloader.py)
- [app/ingestion/ingest_budget.py](app/ingestion/ingest_budget.py)
- [app/ingestion/financial_extractor.py](app/ingestion/financial_extractor.py)
- [app/evaluation/run_phase4_e2e_validation.py](app/evaluation/run_phase4_e2e_validation.py)
- [app/ui/index.html](app/ui/index.html)
- [Dockerfile](Dockerfile)
- [docker-compose.yml](docker-compose.yml)
- [render.yaml](render.yaml)
- [.env.example](.env.example)
- [requirements.txt](requirements.txt)
- [README.md](README.md)

Tests changed:

- [tests/test_api_endpoints.py](tests/test_api_endpoints.py)
- [tests/test_ingestion_and_search.py](tests/test_ingestion_and_search.py)
- [tests/test_retrieval_benchmark.py](tests/test_retrieval_benchmark.py)

No Phase 3 candidate, human-review or benchmark file was regenerated or promoted.

## 5. Major bug fixes

### Ingestion import defect

[app/ingestion/ingest_budget.py](app/ingestion/ingest_budget.py) imported `extract_and_store_financial_records`, but [app/ingestion/financial_extractor.py](app/ingestion/financial_extractor.py) did not previously export it.

The missing function was implemented for document-scoped extraction. It now:

- Reads the target document.
- Extracts records for that document only.
- Deletes and replaces records belonging to that document.
- Does not clear the whole `financial_records` table.

Full extraction was also changed from a destructive table-wide delete to document-scoped reconciliation.

### Invalid PDF handling

Ingestion now:

- Checks file presence.
- Checks the `%PDF` magic header.
- Marks documents as `processing_failed` on ingestion failure.
- Refuses to mark a document processed without persisted chunks.

### Download security

PDF downloads now use TLS verification instead of `verify=False`.

### Category normalization

The raw hybrid/BM25/dense search paths now normalize:

- `guidelines_circulars` to `circulars_memos`
- `finance_manuals` to `finance_manual`

This aligns raw search with the existing engine behavior.

### API error disclosure

Backend `/api/query` and `/api/search` failures now return stable 503 responses and log only exception type, avoiding internal connection details in browser responses.

## 6. Weaviate GraphQL dependency investigation

Repository-wide investigation found:

- No direct project GraphQL query strings.
- No `/v1/graphql` calls.
- No `graphql_raw_query` calls.
- No legacy `weaviate.Client` usage.
- The core application uses Weaviate Python v4 collection operations:
  - `collection.query.hybrid`
  - `collection.query.bm25`
  - `collection.query.near_vector`
  - `collection.query.fetch_objects`
  - collection aggregate operations

The installed client is `weaviate-client 4.23.0`.

Package source verification showed `Collection.aggregate.over_all()` uses gRPC for Weaviate servers `>=1.29.0`. It uses GraphQL only internally for older servers below 1.29.

The live Cloud instance accepted the v4 collection aggregate and returned 65,653 vectors.

No custom raw GraphQL migration was required. The application does not construct or invoke GraphQL itself.

The migration-safe compatibility result:

- Preserve the existing collection.
- Preserve existing object UUIDs and embeddings.
- Preserve existing properties and chunk metadata.
- Use v4 collection APIs.
- Do not re-embed or re-ingest documents.
- Cloud aggregate count now uses a shared v4 helper.

## 7. Weaviate migration or compatibility result

Implemented:

- Shared `get_weaviate_collection_count()` using `collection.aggregate.over_all(total_count=True)`.
- Health, diagnostics and keepalive use the shared v4 count helper.
- Search operations remain v4 collection methods.
- Existing collection name `GovIntelDocument` remains unchanged.
- Existing embedding model remains unchanged.
- Existing reranker remains disabled in production by default.

No collection deletion or re-ingestion was performed.

## 8. Backend stability improvements

FastAPI now provides:

- `/health/live` process liveness.
- `/health/ready` dependency readiness.
- `/health` compatibility alias.
- 4000-character maximum request query length.
- 5–20 top-k validation for query requests.
- 10–50 top-k validation for search requests.
- Configurable 2 MB request body limit.
- Sanitized operational error responses.
- Paginated `/api/documents` with `limit` and `offset`.

Database lifecycle now:

- Requires `DATABASE_URL` unless `ALLOW_SQLITE_FALLBACK=true`.
- Uses PostgreSQL pooling settings.
- Does not silently retry to SQLite for ordinary PostgreSQL failures.
- Supports explicit local table creation only when `DATABASE_AUTO_CREATE=true`.

## 9. Database reliability improvements

The database reset script is now guarded.

Destructive reset requires:

```text
CONFIRM_DATABASE_RESET=true
```

The reset is no longer an ordinary startup operation and cannot run accidentally.

Financial extraction is reconciled per document.

The existing SQL schema remains unchanged:

- `documents`
- `document_chunks`
- `financial_records`

No migration framework or production schema migration was introduced because this hardening initiative did not authorize a production migration.

## 10. Security audit and remediation

### Configuration

Added:

- `CORS_ORIGINS`
- `ADMIN_API_KEY`
- `MAX_REQUEST_BODY_BYTES`
- `ALLOW_SQLITE_FALLBACK`
- `DATABASE_AUTO_CREATE`

`.env` is ignored and was not tracked. A real credential was not printed or copied.

### CORS

`allow_origins=["*"]` was replaced with configurable origins.

Allowed methods are restricted to:

- `GET`
- `POST`
- `OPTIONS`

### API security

Practical protections implemented:

- Query/search length validation.
- Body size middleware.
- Internal errors are not disclosed.
- `/api/diagnostics` requires `ADMIN_API_KEY` when configured.
- If `ADMIN_API_KEY` is absent, diagnostics is disabled with 503.
- Destructive reset operations require explicit confirmation.
- PDF downloads use TLS certificate verification.

Authentication remains not implemented for ordinary read-only endpoints. There is no existing user or role system to reuse.

### Dependency security

The project requirements were updated to:

- Weaviate client `>=4.23,<5`
- Streamlit `>=1.69,<2`
- Pillow `>=13,<14`
- pypdf `>=7.4.2,<8`
- pdfplumber `>=0.11.9,<0.12`
- Camelot `>=2.3,<3`
- sentence-transformers `>=3,<6`

The package vulnerability scan initially found 181 findings in Pillow and pypdf. After upgrades:

- pypdf vulnerabilities were removed.
- 181 findings were reduced to one Pillow finding.
- Remaining finding: Pillow `CVE-2026-137940`, no fix version reported by the audit source.

`python -m pip check` reports one global environment conflict:

- `msgpack-rpc-python 0.4.1` requires Tornado `<5`.
- Project requirements use Tornado `>=6.4,<7`.

This package belongs to the IDE/global environment and is not a project requirement. It remains documented rather than forcibly uninstalling an unrelated tool.

## 11. Chatbot UX improvements

The primary HTML UI now:

- Shows liveness through backend connection status.
- Has bounded chat input.
- Prevents duplicate submissions during loading.
- Keeps loading state visible.
- Preserves clear-chat behavior.
- Displays source passages and page/citation context.
- Renders Markdown answers.
- Uses live document and department APIs.
- Uses live readiness values for document and chunk counts instead of fixed 590/63,068 presentation.
- Does not present 100% Evidence Grounded or fixed category counts as verified live metrics.

Static chart values were removed or replaced:

- The top-department chart loads `/api/budget/top-departments`.
- The budget trend chart displays that no verified live series is available.
- The FRBM chart displays that source-recorded figures are not available.

No frontend chart currently presents unsupported static government figures as live data.

Static publication-count claims were also removed from [app/ui/index.html](app/ui/index.html). The UI now starts with neutral em-dash placeholders and refreshes 632 publications and 63,068 PostgreSQL chunk rows through `/health/ready` when live dependencies are available.

The secondary Streamlit UI previously checked `/health`, whose dependency probes could exceed the three-second UI timeout. It now checks `/health/live` for connection status and uses the current Streamlit `width="stretch"` API instead of deprecated `use_container_width`.

## 12. Citation and answer handling

Existing grounded generation behavior was preserved.

The live smoke query for School Education returned:

- 2026-27 Budget Estimate from SQL evidence.
- Department/page citations.
- Model: `gemini-flash-lite-latest`.
- The answer was generated successfully.

The live CBRO query returned:

- G.O. and CBRO passages.
- Page 1/2/4 citations.
- Multiple exact CBRO procedures.
- No unsupported external claim.

The system distinguishes:

- Budget Estimate
- Revised Estimate
- Actual Expenditure
- Allocation
- Release
- Utilization

Where evidence is insufficient, existing no-evidence behavior remains separate and should not be described as successful retrieval.

## 13. Agriculture functionality retained

Preserved:

- Agriculture department hints.
- Farmer/agriculture query expansion.
- Rythu Bharosa, Annadata Sukhibhava and Sunna Vaddi hints.
- `/api/budget/department` Agriculture lookup.
- `/api/budget/scheme` lookup.
- Agriculture quick prompt.
- Existing Agriculture-related PDFs and documents.

No extensive scheme registry, beneficiary database or separate Agriculture application was introduced.

Important limitation:

- Existing Agriculture records and scheme values still require independent source verification.
- Hardcoded or historical seed values must not be presented as newly verified live data.

## 14. Performance findings

No arbitrary retrieval or chunking optimization was introduced.

Demonstrated live health:

- PostgreSQL connected.
- Weaviate connected.
- 632 document records.
- 63,068 PostgreSQL chunk rows.
- 65,653 live Weaviate objects.

Live smoke search:

- Unfiltered CBRO retrieval returned five relevant passages.
- Category-only retrieval after alias normalization returned five relevant CBRO/memo passages.
- Strict category plus forced `2026-27` year returned zero because the indexed documents carry `General` year metadata.

This is evidence of filter-year metadata behavior, not a retrieval recall benchmark.

No current MRR, nDCG, Recall@K, reranking or latency acceptance claim is made.

## 15. Docker and deployment improvements

Updated [Dockerfile](Dockerfile):

- Uses the existing Python 3.12 slim base.
- Runs as a non-root `appuser`.
- Includes a liveness health check.
- Preserves the existing port behavior.

Updated [docker-compose.yml](docker-compose.yml):

- Local PostgreSQL service with pgvector.
- PostgreSQL health check.
- Application service.
- Explicit database, Weaviate, Gemini and CORS environment values.
- `DATABASE_AUTO_CREATE=true` only for local Compose startup.
- No reset or collection deletion.

Updated [render.yaml](render.yaml):

- Added `/health/live` deployment health check.

Docker validation limitation:

- The Docker CLI was unavailable in this environment.
- `docker compose config` could not be executed.
- Docker Compose and Render YAML were parsed by PyYAML successfully.
- Docker image build and container startup were not verified locally.

## 16. Test commands and actual results

Executed commands:

```powershell
python -m compileall -q app scripts tests
python -m unittest discover -s tests -p 'test*.py'
python -m unittest tests.test_api_endpoints tests.test_ingestion_and_search tests.test_retrieval_benchmark -v
python scripts/validate_phase3_acceptance.py
python scripts/check_phase3_live_gate.py
python -m pip_audit -r requirements.txt
python -m pip check
```

Actual results:

- Python compile: passed.
- Complete offline unittest suite: 122 tests passed, 0 failed.
- Focused API/ingestion/retrieval suite: 33 tests passed, 0 failed.
- Phase 3 acceptance validator: passed structurally and reported `NOT_COMPLETE`.
- Phase 3 live gate: blocked.
- YAML parse: Docker Compose and Render YAML parsed successfully.
- Docker CLI: unavailable.
- Vulnerability audit: pypdf findings resolved; one Pillow 13 CVE remains with no fix version in the audit source.
- `pip check`: one unrelated global IDE package conflict remains.

## 17. Regression testing

Regression coverage passed for:

- FastAPI UI aliases.
- Health endpoint.
- Documents and pagination.
- Query and search endpoints.
- Budget SQL aggregation.
- Request length validation.
- Sanitized internal failures.
- Admin diagnostics protection.
- CORS rejection.
- Ingestion invalid-PDF handling.
- Destructive reset protection.
- Reranker behavior.
- BM25/dense/hybrid mocks.
- Phase 3 benchmark integrity.
- Weaviate v4 count helper.

No production retrieval, embedding or ranking configuration was changed.

## 18. Local/staging deployment results

Local FastAPI smoke tests were executed on ports `8011` and the documented port `8000`.

Verified:

- `/health/live`: alive.
- `/health/ready`: healthy.
- PostgreSQL connected.
- Weaviate connected.
- UI HTTP 200 and HTML content.
- `/api/documents?limit=3&offset=0`: 200 with pagination.
- School Education `/api/query`: successful live grounded response.
- CBRO `/api/query`: successful live grounded response.
- Unfiltered CBRO `/api/search`: 5 passages.
- Category-only normalized CBRO search: 5 passages.
- Overlong query: 422.
- Diagnostics without admin key: 503.
- HTML browser automation: page load, Research tab navigation, chat submission and citation/source rendering verified.
- Browser live counts: 632 publications and 63,068 PostgreSQL chunk rows refreshed successfully.
- Streamlit page loaded at port `8501`; with the liveness fix, its sidebar reported API Server Connected.
- FastAPI and Streamlit processes were stopped after verification.

No staging environment credentials or provider were available for deployment verification.

## 19. Remaining limitations

1. Phase 3 still requires genuine human review of 88 candidates.
2. Live Phase 3 benchmark evaluation was not executed.
3. Docker CLI is unavailable.
4. No public staging deployment was completed.
5. No formal visual screenshot or comprehensive cross-browser suite was run.
6. Streamlit and HTML are maintained in parallel but can drift without a release synchronization process.
7. Pillow has a remaining audit finding with no fix version reported.
8. The global environment has an unrelated `msgpack-rpc-python`/Tornado conflict.
9. Agriculture scheme, GO and subsidy verification remain partial.
10. Static chart values were removed, but existing frontend text still contains historical counts and should be refreshed only from verified APIs.

## 20. Unresolved risks

- Reranker is not production-enabled and historical reranking metrics are not current evidence.
- LLM answer formatting exposed encoding artifacts in some raw PowerShell output, requiring browser-level rendering verification.
- `/api/diagnostics` is disabled unless an admin key is configured.
- Ordinary public mutation operations do not exist today, but authentication is still absent for read-only public functionality.
- Document ingestion is improved but cross-store write reconciliation is not yet a transactional distributed guarantee.
- Existing seed financial values and regex extraction require independent source reconciliation.
- `.env.example` is a template and must not contain real credentials.

## 21. Phase-wise project status

| Phase/workstream | Status |
|---|---|
| Phase 1 | Historically completed |
| Phase 2 | Historically completed |
| Phase 3 | **NOT_COMPLETE** |
| Phase 3 human review | 88 candidates pending |
| Agriculture Intelligence | Partial, not independently verified |
| This hardening initiative | Implemented and locally verified |
| Live benchmark | Not executed |
| Public deployment | Not executed |
| Formal production acceptance | NOT_GRANTED |

## 22. Exact manual steps requiring owner authorization

1. Provide genuine human decisions for the 88 Phase 3 candidates.
2. Import and validate those decisions.
3. Approve live retrieval benchmark execution.
4. Configure a real staging environment.
5. Configure staging CORS and `ADMIN_API_KEY`.
6. Build and run Docker images.
7. Run public/staging UI browser tests.
8. Approve production database migrations.
9. Approve any destructive reset or Weaviate operations.
10. Approve production retrieval ranking changes.
11. Approve public deployment or cloud billing changes.

No committed secrets or credentials are required to complete these steps.

## 23. Recommended final demonstration workflow

1. Start PostgreSQL and Weaviate through the existing environment.
2. Start FastAPI:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

3. Open `http://localhost:8000`.
4. Demonstrate:
   - Health status.
   - School Education SQL query.
   - CBRO hybrid/RAG query.
   - Source-page and document citations.
   - Document repository with pagination.
   - Agriculture quick prompt and limitations.
   - No-evidence/out-of-domain abstention behavior.
5. Show `/health/live` and `/health/ready`.
6. Explain that Phase 3 benchmark acceptance is separate and pending.

## 24. Honest assessment

The platform is ready for a local technical demonstration and further controlled development:

- FastAPI backend starts and serves.
- PostgreSQL and Weaviate read-only dependencies are available.
- Core chatbot query and search paths work.
- Security boundaries are meaningfully improved.
- Ingestion failure handling is improved.
- Docker and environment configuration are prepared.
- The full offline suite passes.

It is not ready to be described as production accepted or formally Phase 3 complete.

The remaining acceptance blockers are external to implementation:

- 88 genuine human reviews.
- Live Phase 3 retrieval evaluation.
- Staging deployment verification.
- Production migration authorization.
- Final vulnerability resolution for Pillow if a fixed package becomes available.
