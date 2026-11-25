# 05 — Improvements Roadmap and Final Verdict

---

## A. What is Already Done Well?
1. **Domain-Specific Text Unscrambler (`app/core/text_decoder.py`):** Solves custom font-encoding subset shifts (+1 character code shift) in official government PDFs, turning unsearchable gibberish (`IFBMUI`, `SFDPSET`) into clean, indexable text (`HEALTH`, `RECORDS`).
2. **Deterministic Dual-Channel Briefing Fallback (`app/core/llm_engine.py:118`):** If the external LLM API times out, rate-limits, or fails, the system automatically builds an executive briefing directly from verified SQL numbers and retrieved document passages, guaranteeing zero broken user responses.
3. **Deterministic SQL Scope Guard (`app/search/query_router.py` & `sql_engine.py`):** Solves the historical hallucination problem in public finance where state-wide totals (~₹2.9 Lakh Crore) get incorrectly attributed to individual welfare schemes (e.g. *Amma Vodi*, *Rythu Bharosa*).
4. **Resilient Vector DB Circuit Breaker (`app/core/weaviate_client.py` & `postgres_search.py`):** Implements a 120-second cooldown circuit breaker with seamless automatic failover to PostgreSQL ILIKE full-text search when the Weaviate Cloud cluster is paused or unreachable.
5. **Clean Web UI & Direct API Integration (`app/ui/index.html` & `app/main.py`):** The single-page application is responsive, displays interactive Chart.js visualizations for budget data, renders markdown, and integrates directly with FastAPI backend routes.

---

## B. Critical Missing Components
1. **Empirical RAG Evaluation Suite:** No ground-truth test dataset; no calculation of Recall@K, Precision@K, MRR, nDCG, Faithfulness, or Answer Correctness.
2. **Working Cross-Encoder Reranker in Deployment:** Reranking is disabled in configuration (`USE_LOCAL_RERANKER=false`), missing from `requirements.txt`, and bypassed at runtime.
3. **Citation-to-Text Attribution Verification:** The API returns all retrieved passages as citations regardless of whether the LLM cited them, and does not verify whether inline citations (`[Source: ..., Page X]`) actually match the evidence.
4. **Structured Table Parser for Budget Volumes:** Tabular pages are tagged `is_tabular` and dropped from text chunks, but are never parsed into the `financial_records` SQL table, causing detailed head-of-account data in Volumes I–VIII to be lost.
5. **Offline Mock Fixtures for Unit Testing:** Tests in `tests/test_api_endpoints.py` and `tests/test_retrieval_pipeline.py` fail in offline or CI environments due to unmocked `SessionLocal()` calls.

---

## C. Improvements Ranked by Priority

### P0 — Critical (Required to claim a properly functioning, verifiable end-to-end RAG system)
1. **Implement RAG Evaluation Pipeline:** Build an automated evaluation suite using Ragas or TruLens measuring Recall@5, MRR, Faithfulness, and Answer Relevance across 50+ human-verified ground-truth questions.
2. **Reconcile Reranker Configuration & Dependencies:** Add `sentence-transformers` to `requirements.txt`, enable reranking by default or integrate a serverless cross-encoder endpoint, and fix the failing `test_cross_encoder_reranker` unit test.
3. **Clean Up Phantom & Broken Code:** Remove or reconnect `langgraph_workflow.py`; fix broken imports in `run_mass_ingestion.py` and `ingest_official_portal.py`; delete dead `chunker.py`.
4. **Implement Inline Citation Verification:** Add a regex post-processor that parses `[Source: ..., Page X]` from LLM outputs and matches them against the retrieved passages, filtering out unreferenced citations from the API response.

### P1 — High (Important for retrieval quality, reliability, and operations)
1. **Structure-Aware Table Parser:** Wire `tabular_pages` from `splitter.py` into a layout-aware table parser (`pdfplumber` or `camelot-py`) to automatically extract head-of-account rows into `financial_records`.
2. **Fix Unit Test Mocking & CI Automation:** Properly mock `SessionLocal`, Weaviate, and Gemini API calls in `tests/test_api_endpoints.py` so the test suite passes offline; add a GitHub Actions CI workflow.
3. **Asynchronous Endpoint Execution:** Convert FastAPI route handlers from synchronous `def` to `async def` and use `httpx.AsyncClient` to avoid thread pool starvation under concurrent load.
4. **Minimum Similarity Threshold:** Add a similarity cutoff (e.g. `distance < 0.55`) in `hybrid_search.py` to trigger explicit abstention on completely irrelevant user queries.

### P2 — Medium (Improves performance, maintainability, and robustness)
1. **In-Memory Query Response Cache:** Implement a Redis or `cachetools.TTLCache` layer for repeated budget queries and keep-alive endpoints.
2. **Dynamic Context Token Budgeting:** Replace hardcoded passage counts (`max_passages=6`) with exact token counting via `tiktoken` to maximize context window utilization without truncation.
3. **OCR Ingestion Fallback:** Integrate `pytesseract` or an OCR microservice for scanned government gazettes and notifications currently skipped during ingestion.
4. **Unify Configuration Settings:** Bind `CHUNK_SIZE` and `CHUNK_OVERLAP` in `Settings` (`config.py`) to eliminate configuration drift between `.env`, `splitter.py`, and documentation.

### P3 — Advanced (Enhancements for enterprise-grade maturity)
1. **Multi-Query Expansion & Sub-Question Decomposition:** Implement query decomposition for complex multi-year, multi-department queries (e.g. splitting *"Compare irrigation and education budget trends over 5 years"* into parallel sub-queries).
2. **Streaming Response Output:** Implement Server-Sent Events (SSE) streaming for real-time word-by-word UI rendering in Streamlit and the Web Portal.
3. **Automated Portal Sync Worker:** Create a scheduled background worker (via Celery or APScheduler) to poll `apfinance.gov.in` weekly for new Government Orders and Budget Releases.

---

## D. Exact Implementation Roadmap

```
Phase 1: Integrity & Test Fixes (Week 1)
  ├── 1. Fix requirements.txt & enable reranker
  ├── 2. Clean dead code (chunker.py, broken mass ingestion scripts)
  └── 3. Mock external calls in test_api_endpoints.py & test_retrieval_pipeline.py

Phase 2: Evaluation Framework (Week 2)
  ├── 1. Curate 50 ground-truth AP Finance QA pairs with document provenance
  ├── 2. Build app/evaluation/evaluate_rag.py with Ragas / TruLens metrics
  └── 3. Benchmark Dense vs BM25 vs Hybrid vs Reranked retrieval

Phase 3: Citation Verification & Grounding (Week 3)
  ├── 1. Implement post-generation citation parser
  ├── 2. Filter API response citations to only LLM-cited passages
  └── 3. Enforce minimum retrieval distance threshold for abstention

Phase 4: Table Parsing & Async Optimization (Week 4)
  ├── 1. Wire tabular_pages into camelot/pdfplumber table extractor
  ├── 2. Convert FastAPI endpoints to async def with httpx.AsyncClient
  └── 3. Implement in-memory TTLCache for repeated queries
```

---

## E. Final Verdict

### 1. Is this genuinely an end-to-end RAG project?
**Yes.** This is genuinely an end-to-end RAG application. It crawls, downloads, cleans, chunks, embeds, indexes, retrieves, and synthesizes natural language answers from official government PDF documents with inline provenance. It is not a wrapper or mock.

### 2. Are all major RAG stages implemented and connected?
**Mostly connected, with notable exceptions.** The core pipeline (Crawling $\rightarrow$ PyMuPDF Loader $\rightarrow$ Text Cleaning $\rightarrow$ Recursive Chunking $\rightarrow$ BGE Embedding $\rightarrow$ Weaviate Vector Store / Supabase SQL $\rightarrow$ Intent Routing $\rightarrow$ Hybrid Retrieval $\rightarrow$ Gemini Synthesis $\rightarrow$ Fallback Briefing) is fully implemented and connected. However:
- **LangGraph** is implemented but completely disconnected from the API.
- **Cross-Encoder Reranking** is implemented but bypassed by default in configuration.
- **Reciprocal Rank Fusion** is implemented as a standalone function but bypassed in favor of native Weaviate hybrid scoring.
- **Tabular parsing** detects tables and separates them, but drops them without indexing into SQL.

### 3. Is retrieval technically strong?
**Yes, for hybrid search and SQL lookups.** Combining 768-dim dense vectors (`bge-base-en-v1.5`), BM25 keyword matching, and a deterministic SQL engine with department alias normalization is an effective architecture for government public finance. However, retrieval lacks a minimum similarity threshold to reject irrelevant queries, and reranking is disabled.

### 4. Is generation sufficiently grounded in retrieved evidence?
**Moderately grounded.** The `SYSTEM_PROMPT` enforces strict anti-hallucination rules and separation between state totals and scheme outlays. The deterministic SQL engine guarantees math accuracy. Furthermore, the deterministic briefing fallback ensures reliable answers if the LLM fails. However, citations are not verified post-generation, meaning the LLM could theoretically output a hallucinated page number without detection.

### 5. Is there a proper evaluation framework?
**No.** This is the project's most significant vulnerability. The evaluation framework is virtually absent (scored at 6.3%). The benchmark script only tests 12 query routing regex strings. There are no retrieval metrics (Recall, Precision, MRR, nDCG) and no generation metrics (Faithfulness, Groundedness, Answer Relevance).

### 6. What prevents this from being considered a mature RAG application?
1. **Total lack of empirical evaluation:** Claims of high precision and retrieval quality are unbacked by published benchmark data.
2. **Disconnected architectural components:** LangGraph, custom RRF, and cross-encoder reranking are promoted in documentation but bypassed or unlinked in the runtime code.
3. **Brittle test suite:** Unit tests do not mock external databases, causing test suite failures in isolated CI/CD environments.
4. **Dropped tabular data:** Complex multi-column budget tables in Volume III Demands for Grants are separated from text chunks but not ingested into structured tables.

### 7. What are the top five improvements that would increase its technical quality the most?
1. **Build a comprehensive Ragas/TruLens evaluation framework** with 50+ ground-truth AP finance queries measuring Recall@5, MRR, Faithfulness, and Answer Correctness.
2. **Reconcile and activate the cross-encoder reranker** (`ms-marco-MiniLM-L-6-v2`) by adding `sentence-transformers` to `requirements.txt` and setting `USE_LOCAL_RERANKER=true`.
3. **Implement post-generation citation verification** to ensure that only passages actually cited by the model are returned to the user, and verify cited page numbers against document metadata.
4. **Clean up phantom and broken code** by either wiring `langgraph_workflow.py` into `main.py` or deleting it, and removing broken ingestion files in `app/ingestion/`.
5. **Implement proper mock fixtures in `tests/test_api_endpoints.py`** so that the entire unit and integration test suite can pass reliably offline and in CI pipelines.
