# 02 — Module-Wise Completion Audit

Audit of modules A through L based on direct source code inspection.

---

## A. Document Ingestion and Data Acquisition — Weight: 10%
**Module Completion Percentage: 86.4% | Weighted Score: 8.64 / 10**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| Supported document formats | Partial | 50% | Only PDF is supported (`app/ingestion/loader.py:194`). No support for DOCX, HTML, or spreadsheets. |
| PDF ingestion | Verified | 100% | PyMuPDFLoader implemented in `app/ingestion/loader.py:171`, organized into subdirectories in `data/raw_pdfs/`. |
| Batch ingestion | Verified | 100% | `run_pipeline()` in `scripts/data_pipeline/run_ingestion.py:114` and `scripts/data_pipeline/ingest_additional_finance_docs.py:270`. |
| Document-level error handling | Verified | 100% | Explicit `try/except` with retry loops (3 attempts) in `run_ingestion.py:149` and `downloader.py:124`. |
| Duplicate document detection | Verified | 100% | Check on `source_url` in `downloader.py:67`, SHA-256 hash validation in `downloader.py:19`, duplicate auditing in `check_duplicates.py`. |
| Idempotent ingestion | Verified | 100% | `delete_document_vectors()` in `app/ingestion/store.py:36` purges stale vectors before inserting new chunks. |
| Incremental ingestion and updates | Partial | 50% | Skips already processed documents (`status == 'processed'`), but lacks remote HTTP ETag or content hash change detection to re-sync updated PDFs. |
| Document deletion and re-ingestion | Verified | 100% | Clean reset routines in `scripts/data_pipeline/reset_weaviate_and_sql.py:19` and `app/db/init_db.py:24`. |
| Source tracking and document identification | Verified | 100% | Database stores `source_url`, `local_path`, `financial_year`, and `category` on `DocumentModel` (`app/db/models.py:12`). |
| Failed ingestion recovery | Partial | 50% | Flags failed downloads as `status='download_failed'` (`downloader.py:107`), but lacks an automated retry queue worker. |
| Ingestion logging and reporting | Verified | 100% | Structured logging throughout all ingestion scripts with batch progress printouts. |

**Technical Assessment:** The batch ingestion scripts in `scripts/data_pipeline/` are robust and feature-rich. However, two ingestion files in `app/ingestion/` (`run_mass_ingestion.py` and `ingest_official_portal.py`) have broken imports (`from app.ingestion.downloader import download_document`), showing that refactored ingestion code was moved to `scripts/` while old files in `app/` were left broken.  
**Remaining Work:** Remove broken scripts in `app/ingestion/`; add HTTP ETag change-detection for live government portal document updates.

---

## B. Parsing, Cleaning and Preprocessing — Weight: 8%
**Module Completion Percentage: 80.0% | Weighted Score: 6.40 / 8**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| PDF text extraction | Verified | 100% | PyMuPDF extraction in `app/ingestion/loader.py:194` and `app/ingestion/pdf_parser.py:10`. |
| Multi-page document handling | Verified | 100% | Page-by-page iteration preserving 1-indexed `page_number` in `loader.py:222`. |
| Tables & tabular data extraction | Partial | 50% | Table density estimation (`estimate_table_density` in `loader.py:152`) tags tabular pages. However, tabular pages are merely separated and discarded from chunking (`splitter.py:47`); they are not parsed into structured relational SQL tables. |
| Headers, footers & page-number handling | Verified | 100% | `strip_go_boilerplate()` in `loader.py:109` removes repetitive GO headers, order separator lines, footers, and page numbers via regex. |
| Broken text & whitespace normalization | Verified | 100% | Regex normalization in `loader.py:145` and `text_decoder.py:103`. |
| Special characters and encoding | Verified | 100% | Custom shifted-font unscrambler (`decode_shifted_pdf_text` in `app/core/text_decoder.py:95`) decodes +1 shifted font subset artifacts (e.g. `IFBMUI` -> `HEALTH`). |
| Empty-page handling | Verified | 100% | Pages < 20 characters after stripping are cleanly skipped (`loader.py:205`). |
| Scanned PDF and OCR support | Missing | 0% | No OCR engine (Tesseract, PaddleOCR, OCRmyPDF) is installed or integrated. Scanned PDFs yield empty text and are skipped. |
| Preservation of page numbers & references | Verified | 100% | Tracks 1-indexed `page_number` and extracts cited GOs into `referenced_gos` list (`loader.py:119`). |
| Complex government report handling | Partial | 50% | Works well on narrative speeches and manuals; struggles with multi-column hierarchical budget matrices in Volume III Demands for Grants. |

**Technical Assessment:** The shifted-font unscrambler in `text_decoder.py` is an outstanding piece of domain engineering that solves an esoteric PDF encoding bug specific to Andhra Pradesh government publications. However, the complete absence of an OCR pipeline means non-digital scans are silently dropped.  
**Remaining Work:** Integrate an OCR fallback (e.g., `pytesseract` or `pypdfium2` rendering) for scanned government circulars; implement multi-column layout table extraction for budget volumes.

---

## C. Chunking and Metadata Management — Weight: 8%
**Module Completion Percentage: 86.4% | Weighted Score: 6.91 / 8**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| Chunking algorithm | Verified | 100% | `RecursiveCharacterTextSplitter` implemented in `app/ingestion/splitter.py:60`. (`app/ingestion/chunker.py` is dead code). |
| Chunk size and overlap | Partial | 50% | Implemented with `chunk_size=2000, chunk_overlap=400` in code (`splitter.py:15`), but `.env` specifies `CHUNK_SIZE=500` which is ignored by `config.py`. README claims 1000/200. |
| Recursive or semantic chunking | Partial | 50% | Uses recursive character splitting; no semantic or embedding-distance boundary detection. |
| Boundary preservation | Verified | 100% | Splits cleanly along separators: `["\n\n", "\n", ". ", " ", ""]` (`splitter.py:63`). |
| Table-aware chunking | Partial | 50% | Detects tabular pages (`is_tabular > 0.55`) and isolates them, but does not split tables with row-header preservation. |
| Page-level metadata | Verified | 100% | `page_number`, `source_file`, `table_density`, and `referenced_gos` stored on chunks (`loader.py:223`). |
| Document-level metadata | Verified | 100% | `title`, `category`, `financial_year`, `language`, `source_url` preserved (`loader.py:78`). |
| Metadata consistency | Verified | 100% | Fully synchronized between Supabase PostgreSQL `document_chunks` and Weaviate object properties (`store.py:103`). |
| Chunk IDs and traceability | Verified | 100% | `supabase_chunk_id`, `chunk_index`, and `weaviate_id` (UUID) tracked across both databases (`store.py:104`). |
| Metadata filtering support | Verified | 100% | Filters on `financial_year` and `category` supported (`hybrid_search.py:116`). |
| Handling of very large documents | Verified | 100% | Streams pages and uploads to Weaviate in batches of 100 objects (`store.py:132`) and SQL in batches of 500. |

**Technical Assessment:** Metadata management is clean, consistent, and traceable. The dual-store approach ensures that relational filters and vector searches share identical UUIDs. Chunk size configuration should be unified.  
**Remaining Work:** Remove unused `app/ingestion/chunker.py`; bind `CHUNK_SIZE` and `CHUNK_OVERLAP` dynamically from `Settings`.

---

## D. Embedding Pipeline — Weight: 7%
**Module Completion Percentage: 90.0% | Weighted Score: 6.30 / 7**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| Embedding model and version | Verified | 100% | `BAAI/bge-base-en-v1.5` configured in `app/core/config.py:16`. |
| Embedding dimensions | Verified | 100% | 768 dimensions strictly enforced in configuration and Weaviate schema. |
| Document embedding generation | Verified | 100% | `embed_texts()` called during document ingestion in `app/ingestion/store.py:86`. |
| Query embedding generation | Verified | 100% | `embed_texts([query])[0]` executed in `app/search/vector_search.py:42` and `hybrid_search.py:112`. |
| Batch processing | Verified | 100% | `batch_size=128` in `SentenceTransformer.encode()` (`embedder.py:106`). |
| Embedding normalization | Partial | 50% | Local model normalizes embeddings (`normalize_embeddings=True`), but Hugging Face Serverless API returns raw feature embeddings without explicit client-side L2 normalization. |
| Rate limits and API failure handling | Partial | 50% | 10s timeout per HF endpoint with local fallback (`embedder.py:38`). However, if both fail, it returns a zero vector `[0.0]*768` (`embedder.py:114`), which silently corrupts vector retrieval without raising an error. |
| Retry mechanisms | Verified | 100% | Tries 3 sequential Hugging Face inference API URLs (`embedder.py:30`). |
| Embedding consistency | Verified | 100% | Ingestion and query retrieval share the exact same `embed_texts()` function and model name. |
| Model changes and re-indexing | Verified | 100% | Migration from 384-dim (`bge-small`) to 768-dim (`bge-base`) documented and automated in `app/db/init_db.py:11`. |

**Technical Assessment:** The hybrid embedder (remote HF API with local fallback) saves cloud container memory on deployment. However, falling back to a zero vector on complete failure is dangerous and should raise an explicit exception instead.  
**Remaining Work:** Enforce client-side L2 vector normalization for HF API responses; replace zero-vector return with an explicit `EmbeddingGenerationError`.

---

## E. Vector Database and Index Management — Weight: 7%
**Module Completion Percentage: 95.5% | Weighted Score: 6.69 / 7**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| Vector database configuration | Verified | 100% | Weaviate Cloud Serverless cluster configured via `Settings` (`app/core/weaviate_client.py:10`). |
| Collection/schema design | Verified | 100% | `GovIntelDocument` collection created with 10 structured properties (`app/ingestion/store.py:103`). |
| Index configuration | Verified | 100% | Default HNSW vector index with Cosine similarity on Weaviate Cloud. |
| Vector storage and retrieval | Verified | 100% | `near_vector` and `hybrid` queries implemented using Weaviate Python Client v4 (`app/search/vector_search.py:58`). |
| Metadata storage | Verified | 100% | All chunk metadata properties stored directly in Weaviate for zero-latency retrieval. |
| SQL/vector database consistency | Partial | 50% | `weaviate_id` tracks vector UUIDs in `document_chunks`. However, writes are not wrapped in a 2-phase commit; if Weaviate succeeds and SQL fails, state drifts. |
| Document-level updates and deletion | Verified | 100% | `delete_document_vectors()` deletes by `document_id` property filter before insert (`store.py:36`). |
| Duplicate vector prevention | Verified | 100% | Pre-insertion deletion guarantees no orphaned or duplicated vector objects. |
| Persistence | Verified | 100% | Cloud-hosted persistent storage on Weaviate Cloud. |
| Connection failure handling | Verified | 100% | Circuit breaker with 120s cooldown in `app/core/weaviate_client.py:25`; automatic failover to `postgres_hybrid_search()`. |
| Collection statistics and index integrity | Verified | 100% | Verified via `/health` (`app/main.py:149`) and `/api/diagnostics` (`app/main.py:204`). |

**Technical Assessment:** Vector database management is exceptionally well-engineered. The circuit breaker and automatic failover to PostgreSQL full-text search ensure high availability even when cloud vector instances pause due to inactivity.  
**Remaining Work:** Implement transaction rollbacks across SQL and Weaviate during ingestion failures.

---

## F. Retrieval System — Weight: 14%
**Module Completion Percentage: 83.3% | Weighted Score: 11.66 / 14**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| **Dense Retrieval** | | | |
| Query embedding | Verified | 100% | Generated via `embed_texts([query])[0]` in `vector_search.py:42`. |
| Similarity metric | Verified | 100% | Cosine distance (`score = 1.0 - distance`) in `vector_search.py:83`. |
| Top-K retrieval | Verified | 100% | Parameterized `top_k` supported across all retrieval functions. |
| Similarity thresholds | Missing | 0% | No minimum similarity score threshold is enforced; low-quality matches are returned regardless of distance. |
| Metadata filtering | Verified | 100% | `Filter.by_property()` for `financial_year` and `category` (`vector_search.py:46`). |
| **Sparse Retrieval** | | | |
| BM25 lexical retrieval | Verified | 100% | Native Weaviate BM25 search over `content` and `title` in `app/search/bm25_search.py:60`. |
| Tokenization and indexing | Verified | 100% | Handled natively by Weaviate inverted index. |
| Exact keyword matching | Verified | 100% | Effective for government terminology (e.g. `CBRO`, `Major Head 2202`, `G.O.Ms.No`). |
| Financial terminology handling | Verified | 100% | Domain synonym expansion dictionary in `app/search/query_router.py:285`. |
| **Hybrid Retrieval** | | | |
| Dense & sparse combination | Verified | 100% | Native Weaviate `query.hybrid()` with `alpha=0.65` in `app/search/hybrid_search.py:128`. |
| Fusion method | Partial | 50% | Uses Weaviate's internal score fusion. A custom `reciprocal_rank_fusion()` function exists in `hybrid_search.py:34`, but is **disconnected and never executed** in the main pipeline. |
| Score normalization | Partial | 50% | Uses internal Weaviate hybrid scoring; custom rank normalization is bypassed. |
| Duplicate result removal | Verified | 100% | Handled via Weaviate object UUID deduplication. |
| Retrieval balancing | Verified | 100% | Configurable `alpha` parameter (default 0.65 dense / 0.35 sparse). |
| Configurable retrieval parameters | Verified | 100% | `top_k`, `alpha`, `candidate_pool_size`, `financial_year`, and `category` exposed. |
| **Query Processing** | | | |
| Query normalization | Verified | 100% | Typo correction dictionary and regex cleaner in `query_router.py:269`. |
| Query rewriting | Partial | 50% | Rule-based query expansion is active; LLM-based restructurer (`structure_query_with_llm`) exists but defaults to rule-based fallback. |
| Query expansion | Verified | 100% | Financial term synonym expansion (`query_router.py:285`). |
| Multi-query retrieval | Missing | 0% | No multi-query generation or sub-question decomposition implemented. |
| Handling of ambiguous queries | Verified | 100% | Router classifies intent into 6 distinct modes (`query_router.py:29`). |
| Numerical and entity questions | Verified | 100% | Department alias resolution (`query_router.py:103`), scheme mapping (`query_router.py:136`), regex year extraction (`query_router.py:100`). |

**Technical Assessment:** The hybrid retrieval engine is robust and well-suited for government finance data. The intent router effectively distinguishes between tabular budget requests and policy narratives. However, the custom RRF fusion function is disconnected dead code, and there is no score threshold cutoff to discard completely irrelevant matches.  
**Remaining Work:** Implement a minimum similarity cutoff threshold (e.g., `min_score=0.45`); connect the custom RRF fusion or remove the dead code.

---

## G. Reranking and Context Construction — Weight: 8%
**Module Completion Percentage: 83.3% | Weighted Score: 6.66 / 8**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| Cross-encoder reranking | Partial | 50% | Reranking function `rerank_candidates()` exists in `app/search/reranker.py:45`, but is **bypassed by default** because `USE_LOCAL_RERANKER=False` in `Settings`, `.env`, and `render.yaml`. `sentence-transformers` is not in `requirements.txt`. |
| Reranker model | Verified | 100% | Configured for `cross-encoder/ms-marco-MiniLM-L-6-v2` (`reranker.py:16`). |
| Reranking input format | Verified | 100% | `(query, passage_content)` pairs formatted for CrossEncoder (`reranker.py:69`). |
| Candidate selection | Verified | 100% | Initial candidate pool size = 15 (`hybrid_search.py:78`). |
| Initial Top-K vs final Top-K | Verified | 100% | 15 candidates retrieved from Weaviate, trimmed to top 5 final passages. |
| Context relevance | Verified | 100% | Uses cross-encoder score if enabled; otherwise preserves Weaviate hybrid score ranking. |
| Context ordering | Verified | 100% | Sorted descending by relevance score (`reranker.py:76`). |
| Context truncation | Partial | 50% | Hardcoded to top 6 passages (`llm_engine.py:238`); lacks dynamic context fitting. |
| Token-budget management | Partial | 50% | No exact BPE/tiktoken token counting; relies on fixed passage counts and character slicing. |
| Duplicate chunk removal | Verified | 100% | Deduplicated by UUID in passages and `(title, year, page)` in citations (`llm_engine.py:260`). |
| Metadata preservation | Verified | 100% | Document title, year, category, and page number injected into context headers (`engine.py:107`). |
| Conflicting information handling | Partial | 50% | Prompt warns against conflating scheme figures with state totals, but lacks algorithmic conflict resolution across contradictory document dates. |

**Technical Assessment:** The cross-encoder reranker logic is correctly written, but disabling it by default in configuration while highlighting it as a core architectural feature in the documentation is misleading. Furthermore, the unit test `test_cross_encoder_reranker` fails when run because of this setting.  
**Remaining Work:** Add `sentence-transformers` to `requirements.txt`; enable `USE_LOCAL_RERANKER=True` or provide a remote cross-encoder inference API endpoint; add token-budget counting via `tiktoken`.

---

## H. LLM Generation and Prompt Engineering — Weight: 10%
**Module Completion Percentage: 89.3% | Weighted Score: 8.93 / 10**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| LLM provider and model config | Verified | 100% | Google Gemini REST API configured in `app/core/config.py:25` and `app/core/llm_engine.py:21`. |
| Generation API integration | Verified | 100% | Direct integration via `httpx.post()` to Google Generative Language API (`llm_engine.py:79`). |
| System prompts | Verified | 100% | `SYSTEM_PROMPT` in `llm_engine.py:25` contains 6 strict government analyst instructions. |
| Context injection | Verified | 100% | Structured context block injected with delimiters (`llm_engine.py:243`). |
| Question-context separation | Verified | 100% | Clear visual and structural separation in prompt (`llm_engine.py:240`). |
| Prompt construction | Verified | 100% | Enforces executive summary, key findings, and document provenance sections. |
| Temperature & settings | Verified | 100% | `temperature: 0.1, maxOutputTokens: 4096` (`llm_engine.py:92`). |
| Maximum token configuration | Verified | 100% | Enforced at 4,096 tokens in API payload. |
| Context-window management | Verified | 100% | Passages fit well within Gemini's 1M token context window. |
| Structured outputs | Partial | 50% | Output enforced via markdown formatting rules; no JSON Schema or Pydantic validation on LLM output. |
| Error handling | Verified | 100% | Sequential candidate model failover (`gemini-3.6-flash` -> `gemini-2.5-flash` -> `gemini-1.5-flash`) (`llm_engine.py:60`). |
| Retry logic | Verified | 100% | 12-second timeout per candidate model with automatic failover (`llm_engine.py:98`). |
| Rate-limit handling | Verified | 100% | Falls back to `build_deterministic_briefing()` if all Gemini models fail or rate-limit (`llm_engine.py:316`). |
| Streaming responses | Missing | 0% | Not implemented; requests block until complete text is received. |

**Technical Assessment:** The generation stage is well-designed with exceptional fallback handling. If the Gemini API is unreachable or rate-limited, the system seamlessly generates a deterministic markdown briefing directly from SQL tables and retrieved passages, preventing broken user experiences.  
**Remaining Work:** Implement streaming SSE (`StreamingResponse`) in FastAPI and Streamlit; integrate Pydantic structured output validation.

---

## I. Grounding, Citations and Hallucination Control — Weight: 8%
**Module Completion Percentage: 75.0% | Weighted Score: 6.00 / 8**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| Source attribution | Verified | 100% | Document title, year, category, and page number attributed on all findings. |
| Page-level citations | Verified | 100% | Formatted as `[Source: <Title>, <Financial Year>, Page <Page Number>]` (`llm_engine.py:31`). |
| Document-level citations | Verified | 100% | Structured citation dictionaries generated (`llm_engine.py:264`). |
| Citation-to-chunk traceability | Partial | 50% | Passages carry `weaviate_id` and `document_id`. However, the API returns **all retrieved passages as citations**, even if the LLM did not reference them in its generated answer. |
| Citation correctness | Partial | 50% | Prompt instructs LLM to generate inline citations, but there is **no post-generation verification parser** checking whether the cited page matches the actual evidence passage. |
| Grounding in retrieved context | Partial | 50% | Prompt rule 1 mandates grounding, but no automated NLI or hallucination detection check (e.g. Ragas faithfulness) is run on the output. |
| Unsupported questions handling | Verified | 100% | Prompt rule 1 instructs model to abstain from fabricating unverified provisions (`llm_engine.py:29`). |
| Abstention mechanisms | Verified | 100% | Explicit abstention message returned when no evidence is found (`llm_engine.py:228`). |
| Low-relevance retrieval handling | Partial | 50% | Handled via prompt instructions, but retrieval lacks a score threshold cutoff. |
| Contradictory evidence handling | Partial | 50% | Scope guard prevents scheme vs total conflation; lacks cross-year discrepancy reconciliation. |
| Financial number accuracy | Verified | 100% | Deterministic SQL engine guarantees mathematical precision for macro totals (`sql_engine.py:340`). |
| Separation of evidence from interpretation | Verified | 100% | Prompt forces separation into Executive Summary, Key Findings, and Document Context. |

**Technical Assessment:** Numerical accuracy is protected by the deterministic SQL engine, eliminating math hallucinations. However, citation generation has a critical gap: the frontend citations list displays every retrieved chunk regardless of whether the model used it, and inline LLM citations are not validated against source page metadata.  
**Remaining Work:** Implement a citation alignment parser that extracts inline `[Source: ..., Page X]` tags from the generated text and verifies them against the retrieved evidence bundle before displaying them in the UI.

---

## J. Evaluation Framework — Weight: 12%
**Module Completion Percentage: 6.3% | Weighted Score: 0.76 / 12**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| **Retrieval Evaluation** | | | |
| Ground-truth QA / passage dataset | Missing | 0% | No annotated ground-truth passage retrieval dataset exists in the repository. |
| Recall@K | Missing | 0% | Not measured or implemented anywhere in code. |
| Precision@K | Missing | 0% | Not measured or implemented anywhere in code. |
| MRR (Mean Reciprocal Rank) | Missing | 0% | Not measured or implemented anywhere in code. |
| nDCG | Missing | 0% | Not measured or implemented anywhere in code. |
| Hit Rate | Missing | 0% | Not measured or implemented anywhere in code. |
| **Generation Evaluation** | | | |
| Answer correctness | Missing | 0% | Not measured. |
| Answer relevance | Missing | 0% | Not measured. |
| Faithfulness / groundedness | Missing | 0% | No evaluation using Ragas, TruLens, or G-Eval. |
| Context relevance | Missing | 0% | Not measured. |
| Citation correctness | Missing | 0% | Not measured. |
| Hallucination rate | Missing | 0% | Not measured. |
| **Comparative Evaluation** | | | |
| Dense vs BM25 | Missing | 0% | No comparative benchmark script exists. |
| Dense vs Hybrid | Missing | 0% | No comparative benchmark script exists. |
| Hybrid vs Hybrid + Reranking | Missing | 0% | No comparative benchmark script exists. |
| Top-K parameter sensitivity | Missing | 0% | No parameter ablation tests exist. |
| Chunking strategy comparison | Missing | 0% | No comparative tests between chunk sizes. |
| **Evaluation Methodology** | | | |
| Fixed evaluation dataset | Partial | 50% | `app/evaluation/benchmark.py:20` contains a fixed list of 12 queries, but they test **only Query Router classification**. |
| Reproducible experiments | Partial | 50% | `benchmark.py` can be executed, but produces only a router classification percentage. |
| Human-verified ground truth | Missing | 0% | No verified QA pairs exist. |
| Automated evaluation | Partial | 50% | Router accuracy is automated (12 queries). |
| LLM-as-a-judge | Missing | 0% | No LLM-as-a-judge implementation. |
| Evaluation reports and stored results | Missing | 0% | No evaluation reports, JSON artifact outputs, or historical benchmark logs exist. |
| Error analysis | Missing | 0% | No failure mode analysis or confusion matrices. |

**Technical Assessment:** This is the single weakest area of the project. The docstring of `app/evaluation/benchmark.py` claims to measure *"Recall@K and MRR for BM25 and Vector search, Evidence & Citation coverage, and Correctness of deterministic SQL queries"*, but the actual code only tests `route_query()` against 12 hardcoded strings. The system has **not been empirically evaluated** as a RAG pipeline.  
**Remaining Work:** Implement a comprehensive Ragas / TruLens evaluation pipeline measuring Recall@5, MRR, Faithfulness, and Answer Relevance against a curated dataset of 50 verified AP Finance questions.

---

## K. Testing and Reliability — Weight: 4%
**Module Completion Percentage: 59.1% | Weighted Score: 2.36 / 4**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| Unit tests | Verified | 100% | Unit tests implemented in `tests/test_search_pipeline.py`, `tests/test_retrieval_pipeline.py`, `tests/test_ingestion_and_search.py`. |
| Integration tests | Partial | 50% | Tests exist but mix unit testing with unmocked live network calls. |
| API tests | Partial | 50% | `tests/test_api_endpoints.py` tests REST routes with `TestClient`, but fails in isolated environments because `/health` instantiates `SessionLocal()` directly, bypassing the SQLite mock fixture. |
| Ingestion tests | Verified | 100% | `tests/test_ingestion_and_search.py` tests Telugu filtering, splitter boundaries, and SHA-256 calculation offline. |
| Retrieval tests | Partial | 50% | `test_retrieval_pipeline.py` fails on `test_cross_encoder_reranker` when run in default config because `USE_LOCAL_RERANKER=False`. |
| Generation tests | Partial | 50% | `test_gemini.py` and `test_live_pipeline.py` are manual ad-hoc scripts requiring live external API keys, not automated unit tests. |
| End-to-end tests | Partial | 50% | `tests/test_live_pipeline.py` runs end-to-end queries, but is an interactive console script, not an automated assertion test. |
| Database tests | Verified | 100% | SQLite in-memory tests for `FinancialRecordModel` and SQL aggregations (`test_search_pipeline.py:64`). |
| Mocking of external services | Missing | 0% | External calls to Weaviate Cloud, Supabase PostgreSQL, and Google Gemini are **not mocked** in unit test suites. |
| Error and edge-case testing | Verified | 100% | Tested for Telugu script stripping, corrupted PDF magic bytes, and database reconnects. |
| Test coverage | Missing | 0% | No coverage configuration (`.coveragerc`, `pytest-cov`), and no CI test execution workflow. |

**Technical Assessment:** The test suite has severe reliability issues. Because external database connections are not properly mocked, tests hang or fail when run in offline or sandboxed environments. Furthermore, `tests/test_vector_search.py` attempts to access `DocumentChunkModel.embedding`, a column that does not exist in the database schema.  
**Remaining Work:** Add `unittest.mock` / `pytest-mock` patches for `SessionLocal`, Weaviate client, and Gemini API; fix broken column reference in `tests/test_vector_search.py`; set up GitHub Actions CI with automated pytest execution.

---

## L. Deployment, Security and Operational Readiness — Weight: 4%
**Module Completion Percentage: 82.1% | Weighted Score: 3.28 / 4**

| Requirement | Status | Score | Evidence |
|---|:---:|:---:|---|
| Deployment configuration | Verified | 100% | `render.yaml`, `Dockerfile`, `Procfile`, and `vercel.json` present and configured. |
| Frontend/backend connectivity | Verified | 100% | CORS middleware enabled (`allow_origins=["*"]`), Streamlit connects via `API_BASE_URL`, Web portal served directly from root `/`. |
| Environment variable management | Verified | 100% | Configured via `pydantic-settings` in `app/core/config.py:5` with `.env.example` template. |
| API key security | Verified | 100% | All secrets loaded via environment variables; `.env` is properly ignored in `.gitignore`. |
| Input validation | Verified | 100% | Pydantic request models (`QueryRequest`, `SearchRequest`) validate string inputs and enforce bounds on `top_k` (1 to 20). |
| File upload security | Verified | 100% | No arbitrary public upload endpoint; downloads are initiated server-side from whitelisted portal domains with magic byte verification. |
| Database access controls | Partial | 50% | Uses pooled connection strings, but lacks fine-grained database role separation or Row Level Security (RLS). |
| Error handling | Verified | 100% | Global exception handling in FastAPI endpoints and graceful fallback to deterministic briefings. |
| Logging | Verified | 100% | Standardized logging configured across all backend modules. |
| Monitoring | Verified | 100% | Live `/health` and `/api/diagnostics` endpoints inspect DB and vector cluster status. |
| API health checks | Verified | 100% | Non-blocking startup lifespan (`main.py:49`) with active keep-alive endpoint (`main.py:233`). |
| Performance and latency | Partial | 50% | Sequential external API calls (HF Embedder -> Weaviate -> Gemini) introduce 2.5–5.0s query latency; no caching layer (Redis / in-memory LRU) implemented. |
| Scalability considerations | Partial | 50% | Route handlers are declared synchronous (`def` instead of `async def`), blocking worker threads during external HTTP requests. |
| Dependency management | Partial | 50% | `requirements.txt` is missing critical packages (`sentence-transformers`, `torch`) present in the local virtual environment and required for reranking. |

**Technical Assessment:** Operational readiness is solid for a prototype. The `/health`, `/api/diagnostics`, and `/api/keepalive` endpoints show excellent foresight in preventing cloud free-tier clusters from pausing. However, missing dependencies in `requirements.txt` and synchronous blocking endpoint handlers hinder production scalability.  
**Remaining Work:** Update `requirements.txt` with missing packages; convert route handlers to asynchronous execution (`async def` with `httpx.AsyncClient`); add an in-memory query response cache (e.g. `cachetools.TTLCache`).
