# Comprehensive End-to-End RAG Technical Audit
**Project:** Andhra Pradesh Government Public Finance Intelligence Platform  
**Repository:** https://github.com/hemanth-sai-2203/ap-gov-finance-intel  
**Local Workspace:** `c:\Users\heman\Desktop\project_working\Gov_intelligence_platform`  
**Audit Date:** November 25, 2026  
**Auditor:** Senior RAG / LLM Systems Architect & Technical Reviewer  

---

# EXECUTIVE SUMMARY & VERDICT

| Metric | Score | Classification |
|---|:---:|---|
| **Overall Project Completion** | **74.6%** | **Functional system with meaningful missing components** |
| **Core RAG Implementation Completeness** | **84.5%** | Working hybrid pipeline with architectural disconnects |
| **Evaluation Maturity** | **6.3%** | Early-stage / Near-absent (Critical Gap) |
| **Production Readiness** | **68.0%** | Prototype deployable, but brittle dependencies and test suite |

### Top Technical Findings:
1. **Genuinely Functional Core Hybrid Flow:** The dual-retrieval architecture combining **Weaviate Cloud Hybrid Search** (dense 768-dim `bge-base-en-v1.5` + sparse BM25) and **Supabase PostgreSQL Deterministic SQL** with Google Gemini generation is functional and handles government finance queries effectively. The shifted-font unscrambler (`app/core/text_decoder.py`) and Telugu script filter (`app/ingestion/loader.py`) are domain-specific implementations.
2. **Disconnected Pipeline Components (Phantom Implementations):**
   - **LangGraph Workflow (`app/core/langgraph_workflow.py`):** Advertised in documentation and imported as a dependency, but completely disconnected from the live application. The main API (`app/main.py`) routes exclusively through `app/core/query_pipeline.py`.
   - **Cross-Encoder Reranker (`app/search/reranker.py`):** Advertised as `ms-marco-MiniLM-L-6-v2` re-scoring top 15 candidates down to 5. In reality, `USE_LOCAL_RERANKER` defaults to `False` in `Settings`, `.env`, and `render.yaml`; `sentence-transformers` is omitted from `requirements.txt`; and the unit test `test_cross_encoder_reranker` fails under default configuration because it falls back to slicing `candidates[:top_k]`.
   - **Reciprocal Rank Fusion (`app/search/hybrid_search.py`):** The `reciprocal_rank_fusion` function is defined, but Weaviate's native hybrid endpoint is called directly, bypassing the custom RRF implementation entirely.
   - **Legacy Ingestion Scripts:** `app/ingestion/run_mass_ingestion.py` and `app/ingestion/ingest_official_portal.py` crash immediately on import with `ImportError: cannot import name 'download_document' from 'app.ingestion.downloader'`.
3. **Severe Evaluation Deficit:** The evaluation suite (`app/evaluation/benchmark.py`) consists solely of a 12-item regex classification test for `query_router.py`. There are **zero** retrieval metrics (Recall@K, Precision@K, MRR, nDCG), **zero** generation metrics (Faithfulness, Groundedness, Answer Relevance), and **zero** comparative benchmarks.
4. **Citation Disconnect:** Citations displayed in the UI include **all retrieved passages** regardless of whether the LLM actually cited or relied upon them in the generated answer text. There is no post-generation attribution verification.

---

# PART 1 — COMPLETE ARCHITECTURE RECONSTRUCTION

## 1.1 Verified End-to-End Data Flow

The following data flow was reconstructed through direct source code inspection:

```
[Official Portal: apfinance.gov.in]
           │
           ▼
[Data Acquisition: scripts/data_pipeline/run_ingestion.py & ingest_additional_finance_docs.py]
  • Downloads PDF to data/raw_pdfs/<category>/
  • Validates magic bytes (%PDF) [app/ingestion/downloader.py:101]
  • Registers DocumentModel in Supabase PostgreSQL [app/db/models.py:12]
           │
           ▼
[PDF Text Extraction & Cleaning: app/ingestion/loader.py]
  • PyMuPDFLoader page extraction
  • Telugu Script Filter (>70% non-English dropped, inline Telugu stripped) [loader.py:17]
  • AP Finance Boilerplate Stripper (Abstract, GO orders, footers removed) [loader.py:109]
  • Table Density Estimator (>0.55 marked is_tabular) [loader.py:152]
           │
           ▼
[Text Chunking: app/ingestion/splitter.py]
  • Separates prose pages from tabular pages (tabular pages currently discarded)
  • RecursiveCharacterTextSplitter: chunk_size=2000, chunk_overlap=400 [splitter.py:60]
  • Preserves page_number, chunk_index, referenced_gos metadata
           │
           ▼
[Embedding Generation: app/ingestion/embedder.py]
  • Model: BAAI/bge-base-en-v1.5 (768 dimensions)
  • Priority 1: Hugging Face Serverless Inference API [embedder.py:19]
  • Priority 2: Local SentenceTransformer (CPU multi-threaded, batch_size=128) [embedder.py:101]
  • Failure Fallback: Returns zero-vector [0.0]*768 (Silent degradation risk) [embedder.py:114]
           │
           ▼
[Dual-Storage Persistence: app/ingestion/store.py]
  • Weaviate Cloud (Collection 'GovIntelDocument'): 768-dim vectors + full text + metadata properties
  • Supabase PostgreSQL ('document_chunks' table): Chunk text + metadata (NO vector column)
  • Idempotency: delete_document_vectors() executes prior to insertion [store.py:44]
           │
           ▼
[USER NATURAL LANGUAGE QUERY]
           │
           ▼
[Query Normalization & Routing: app/search/query_router.py]
  • Typo correction & phonetic normalization ('budjet' -> 'budget') [query_router.py:270]
  • Temporal parsing (Extracts '2026-27', 'across all years') [query_router.py:100]
  • Entity extraction & alias mapping (e.g. 'irrigation' -> 'Water Resources') [query_router.py:103]
  • Domain synonym expansion ('re-appropriation' -> powers/savings transfer) [query_router.py:285]
  • Intent classification: GREETING | SQL | RAG | HYBRID | COMPARISON | CATALOG [query_router.py:29]
           │
           ├──────────────────────────────────────┐
           ▼                                      ▼
[Deterministic SQL Engine]             [Hybrid Document Retrieval]
[app/search/sql_engine.py]             [app/search/hybrid_search.py]
  • Queries Supabase PostgreSQL          • Primary: Weaviate Cloud query.hybrid()
  • Aggregates official outlays (BE/RE)    (alpha=0.65 dense, 0.35 BM25) [hybrid_search.py:128]
  • Matches department & schemes         • Failover: PostgreSQL ILIKE full-text search
  • Filters sub-aggregates to prevent      if Weaviate cluster paused [postgres_search.py:44]
    double counting [sql_engine.py:340]           │
           │                                      ▼
           │                           [Reranker Gate: app/search/reranker.py]
           │                             • Check: USE_LOCAL_RERANKER == True?
           │                             • FALSE (Default): Bypass reranker -> candidates[:top_k]
           │                             • TRUE: CrossEncoder(ms-marco-MiniLM-L-6-v2)
           │                                      │
           └──────────────────┬───────────────────┘
                              │
                              ▼
[Evidence Packager: app/search/engine.py: EvidenceBundle]
  • Combines SQL records + ranked text passages
  • Runs decode_shifted_pdf_text() to reverse +1 font code shifts [engine.py:106]
  • Formats structured context text block
                              │
                              ▼
[Generation Engine: app/core/llm_engine.py]
  • Anti-hallucination SYSTEM_PROMPT with 6 strict government analysis rules [llm_engine.py:26]
  • Provider: Google Gemini REST API (gemini-3.6-flash / gemini-2.5-flash) [llm_engine.py:53]
  • Fallback: build_deterministic_briefing() if Gemini API fails/times out [llm_engine.py:118]
                              │
                              ▼
[Response & Provenance Packaging: app/core/query_pipeline.py]
  • Returns JSON: answer, structured citations list, query_type, routing_metadata
  • UI Rendering: Streamlit Dashboard (`app/ui/streamlit_app.py`) & FastAPI HTML (`app/ui/index.html`)
```

---

## 1.2 System Architecture Reconstruction Diagram

```mermaid
flowchart TD
    subgraph Client_Layer ["Client & Interface Layer"]
        UI_Web["FastAPI Portal UI (app/ui/index.html)<br/>[Vanilla JS, Chart.js, Marked.js]"]
        UI_Streamlit["Streamlit Dashboard (app/ui/streamlit_app.py)<br/>[Plotly Express, Pandas]"]
    end

    subgraph API_Layer ["API Layer (app/main.py)"]
        FastAPI_App["FastAPI Application (Port 10000 / 8000)"]
        EP_Query["POST /api/query"]
        EP_Search["POST /api/search"]
        EP_Health["GET /health"]
        EP_Diag["GET /api/diagnostics"]
        EP_Budget["GET /api/budget/*"]
        EP_Docs["GET /api/documents"]
    end

    subgraph Orchestration ["Query Orchestration (app/core/)"]
        Pipeline["query_pipeline.py: run_query()"]
        LangGraph_Box["langgraph_workflow.py<br/><b>[DISCONNECTED / UNUSED IN API]</b>"]
        style LangGraph_Box fill:#fbb,stroke:#f00,stroke-dasharray: 5 5
    end

    subgraph Routing ["Intent Routing & Normalization (app/search/query_router.py)"]
        Router["route_query()"]
        TypoFix["clean_query_text() (Regex & Phonetics)"]
        EntityRes["Entity & Dept Alias Resolver"]
        SynonymExp["Domain Synonym Expander"]
    end

    subgraph Retrieval_Layer ["Retrieval Engines (app/search/)"]
        SQL_Engine["sql_engine.py: Deterministic SQL<br/>(get_department_allocation, get_total_budget)"]
        Hybrid_Engine["hybrid_search.py: Weaviate Hybrid<br/>(Dense 768d + Sparse BM25, alpha=0.65)"]
        PG_Fallback["postgres_search.py: Fallback ILIKE<br/>(Triggered when Weaviate offline)"]
        RRF_Func["reciprocal_rank_fusion()<br/><b>[DISCONNECTED / UNUSED]</b>"]
        style RRF_Func fill:#fbb,stroke:#f00,stroke-dasharray: 5 5
        Reranker["reranker.py: ms-marco-MiniLM-L-6-v2<br/><b>[BYPASSED: USE_LOCAL_RERANKER=False]</b>"]
        style Reranker fill:#fff3cd,stroke:#ffc107,stroke-dasharray: 5 5
    end

    subgraph Data_Storage ["Persistent Storage Layer"]
        Postgres_DB[("Supabase PostgreSQL<br/>• documents<br/>• document_chunks (text only)<br/>• financial_records")]
        Weaviate_Cloud[("Weaviate Cloud (Serverless)<br/>• Collection: GovIntelDocument<br/>• 768-dim Dense Vectors + BM25")]
        Local_Disk[("Local Storage<br/>data/raw_pdfs/<br/>780 PDF files (2.46 GB)")]
    end

    subgraph Generation_Layer ["Synthesis & Grounding (app/core/llm_engine.py)"]
        Prompt_Builder["Prompt Construction & Context Injection"]
        Font_Decoder["text_decoder.py: decode_shifted_pdf_text()"]
        Gemini_API["Google Gemini REST API<br/>(gemini-3.6-flash / 2.5-flash)"]
        Fallback_Briefing["build_deterministic_briefing()<br/>(Zero-hallucination offline fallback)"]
    end

    subgraph Ingestion_Pipeline ["Ingestion & Preprocessing Pipeline"]
        Scraper["scraper.py / audit_entire_portal.py"]
        Downloader["downloader.py: download_pdf()"]
        Loader["loader.py: PyMuPDFLoader + Telugu/Boilerplate Filter"]
        Splitter["splitter.py: RecursiveCharacterTextSplitter (2000/400)"]
        Embedder["embedder.py: BAAI/bge-base-en-v1.5 (HF API / Local ST)"]
        Store["store.py: store_document_chunks()"]
        
        Broken_Ingest1["run_mass_ingestion.py<br/><b>[BROKEN: ImportError]</b>"]
        style Broken_Ingest1 fill:#fbb,stroke:#f00,stroke-dasharray: 5 5
        Broken_Ingest2["ingest_official_portal.py<br/><b>[BROKEN: ImportError]</b>"]
        style Broken_Ingest2 fill:#fbb,stroke:#f00,stroke-dasharray: 5 5
        Dead_Chunker["chunker.py<br/><b>[DEAD CODE: Unimported]</b>"]
        style Dead_Chunker fill:#fbb,stroke:#f00,stroke-dasharray: 5 5
    end

    %% Connections
    UI_Web --> EP_Query & EP_Search & EP_Health & EP_Budget & EP_Docs
    UI_Streamlit --> EP_Query & EP_Health & EP_Budget & EP_Docs
    EP_Query --> Pipeline
    Pipeline --> Router
    Router --> TypoFix --> EntityRes --> SynonymExp
    SynonymExp -->|SQL / Comparison| SQL_Engine
    SynonymExp -->|RAG / Hybrid| Hybrid_Engine
    SQL_Engine --> Postgres_DB
    Hybrid_Engine -->|Query Vector (embedder.py)| Weaviate_Cloud
    Hybrid_Engine -.->|On Failure| PG_Fallback
    PG_Fallback --> Postgres_DB
    Hybrid_Engine --> Reranker
    SQL_Engine & Reranker --> Prompt_Builder
    Prompt_Builder --> Font_Decoder --> Gemini_API
    Gemini_API -.->|Timeout / Error| Fallback_Briefing
    Gemini_API & Fallback_Briefing --> Pipeline

    %% Ingestion flow
    Scraper --> Downloader --> Local_Disk
    Downloader --> Loader --> Splitter --> Embedder --> Store
    Store --> Weaviate_Cloud & Postgres_DB
```

---

## 1.3 Detailed Component Inventory

### Frontend Architecture
- **Web Portal (`app/ui/index.html`):** Single-page application (1,454 lines) built with HTML5, vanilla JavaScript, Tailwind-like custom CSS variables, Chart.js for financial trend charts, and Marked.js for markdown rendering. Served directly by FastAPI at `/` and `/ui`. Communicates via asynchronous `fetch` calls to `/api/query`, `/api/stats`, `/api/documents`, and `/api/budget/*`.
- **Streamlit Dashboard (`app/ui/streamlit_app.py`):** Multi-tab exploratory dashboard (262 lines) using Streamlit, Plotly Express, and Pandas. Connects via HTTP to `API_BASE_URL`.

### Backend Architecture
- **FastAPI Core (`app/main.py`):** 423 lines. Non-blocking ASGI lifespan startup (`@asynccontextmanager`). CORS middleware allows all origins.
- **REST Endpoints Implemented:**
  - `GET /` & `GET /ui`: Serves web portal HTML.
  - `GET /health`: Actively probes Supabase PostgreSQL and Weaviate Cloud.
  - `GET /api/diagnostics`: Reports configuration presence and cloud backend connectivity.
  - `GET /api/keepalive`: Heartbeat endpoint pinging both databases to prevent cloud free-tier pause.
  - `GET /api/stats`: Aggregate counts of documents, chunks, and categories.
  - `POST /api/query`: Primary intelligence pipeline endpoint.
  - `POST /api/search`: Raw hybrid document search without LLM generation.
  - `GET /api/documents`: Document catalog listing with optional category/year filtering.
  - `GET /api/budget/total`: Deterministic SQL aggregate budget estimates for a fiscal year.
  - `GET /api/budget/department`: Department allocation records.
  - `GET /api/budget/scheme`: Specific welfare scheme allocations.
  - `GET /api/budget/top-departments`: Top departments ranked by allocation.

### Database Architecture
- **Relational Metadata (Supabase PostgreSQL):**
  - `documents` table (`app/db/models.py:12`): Document catalog with `title`, `category`, `financial_year`, `language`, `source_url`, `local_path`, `total_pages`, `total_chunks`, `status`.
  - `document_chunks` table (`app/db/models.py:35`): Relational metadata and chunk text with `document_id`, `chunk_index`, `page_number`, `content`, `weaviate_id`, `chunk_metadata`. **Note:** Contains **no vector column**; all vector search is offloaded to Weaviate.
  - `financial_records` table (`app/db/models.py:56`): Structured budget line items with `financial_year`, `department`, `scheme_name`, `head_of_account`, `budget_estimate_cr`, `revised_estimate_cr`, `actual_expenditure_cr`.
- **Vector Database (Weaviate Cloud):**
  - Collection: `GovIntelDocument`.
  - Distance Metric: Cosine similarity.
  - Properties: `document_id`, `supabase_chunk_id`, `title`, `category`, `financial_year`, `language`, `page_number`, `chunk_index`, `content`, `referenced_gos`, `table_density`.

### External Services and Models
- **LLM Synthesis:** Google Gemini (`gemini-3.6-flash`, `gemini-2.5-flash`, `gemini-1.5-flash`) via direct REST API calls using `httpx`.
- **Embeddings:** `BAAI/bge-base-en-v1.5` (768 dimensions) via Hugging Face Serverless Inference API with local `SentenceTransformer` fallback.
- **Reranker:** `cross-encoder/ms-marco-MiniLM-L-6-v2` (configured, but bypassed at runtime).

### Deployment Infrastructure
- `Dockerfile`: Debian-based container (`python:3.12-slim`), installs `requirements.txt`, binds Uvicorn to `${PORT:-7860}`.
- `render.yaml`: Defines Render Web Service on Python 3.12, sets environment variables, executes `pip install -r requirements.txt`.
- `Procfile`: `web: uvicorn app.main:app --host 0.0.0.0 --port 10000`.
- `vercel.json`: URL rewrites to `/app/ui/index.html`.

---

# PART 2 — MODULE-WISE COMPLETION AUDIT

Each requirement is scored based on direct code verification:
- **Fully implemented and verified:** 100% credit.
- **Partially implemented:** 50% credit (with technical justification).
- **Not implemented / Broken:** 0% credit.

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

---

# PART 3 — END-TO-END EXECUTION VERIFICATION

To verify execution without incurring API costs or triggering bulk re-indexing, we traced the exact code path for the representative query:  
**Query:** *"What is the total budget allocation for School Education in 2026-27?"*

### Stage-by-Stage Trace:

```
1. REQUEST RECEIPT
   • Route Handler: intelligence_query() [app/main.py:284]
   • Input: QueryRequest(query="What is the total budget allocation for School Education in 2026-27?", top_k=5)
   • Calls: app.core.query_pipeline.run_query()

2. INTENT CLASSIFICATION & ENTITY EXTRACTION
   • Function: route_query() [app/search/query_router.py:171]
   • Input: "What is the total budget allocation for School Education in 2026-27?"
   • Execution:
     - clean_query_text(): Normalizes whitespace and fixes common typos.
     - Year Extractor: YEAR_RANGE_PATTERN regex matches "2026-27".
     - Department Extractor: DEPARTMENT_HINTS matches "education" -> "School Education".
     - Intent Classifier: Matches NUMERICAL_PATTERNS (r'\btotal\b', r'\ballocation\b', r'\bbudget\b').
   • Output: Routing Dictionary:
     {
       "query_type": QueryType.SQL,
       "primary_year": "2026-27",
       "department": "School Education",
       "all_years": ["2026-27"],
       "category_filter": None,
       "scheme": None
     }
   • Connected to next stage: YES.

3. DETERMINISTIC SQL RETRIEVAL
   • Function: get_department_allocation() [app/search/sql_engine.py:54]
   • Input: department_name="School Education", financial_year="2026-27"
   • Execution:
     - get_department_search_terms() maps "School Education" -> ["School Education", "Education"].
     - Executes SQLAlchemy query on Supabase PostgreSQL:
       SELECT * FROM financial_records LEFT OUTER JOIN documents ...
       WHERE department ILIKE '%School Education%' AND financial_year = '2026-27';
   • Output: List of structured financial record dictionaries (budget_estimate_cr, revised_estimate_cr).
   • Connected to next stage: YES.

4. HYBRID VECTOR & BM25 RETRIEVAL (SUPPLEMENTARY PASSAGES)
   • Function: hybrid_search() [app/search/hybrid_search.py:74]
   • Input: query, top_k=5, alpha=0.65, financial_year="2026-27"
   • Execution:
     - embed_texts([query]) [app/ingestion/embedder.py:86] generates 768-dim dense vector.
     - Executes collection.query.hybrid() on Weaviate Cloud with financial_year filter.
     - (Failover Guard): If Weaviate connection fails, catches exception and invokes postgres_hybrid_search().
   • Output: 15 candidate passages with document_id, page_number, content.
   • Connected to next stage: YES.

5. RERANKING STAGE
   • Function: rerank_candidates() [app/search/reranker.py:45]
   • Input: candidates (15 passages), top_k=5
   • Execution:
     - Calls get_reranker().
     - Check: settings.USE_LOCAL_RERANKER is False.
     - Function returns None.
     - Fallback executes: returns candidates[:5] directly without cross-encoder scoring.
   • Connected to next stage: YES (bypassed).

6. EVIDENCE PACKAGING
   • Class: EvidenceBundle [app/search/engine.py:53]
   • Execution:
     - Assembles sql_records and top 5 passages.
     - Executes decode_shifted_pdf_text() [app/core/text_decoder.py:95] on passage content.
     - Generates context_text string via get_context_text() [engine.py:65].
   • Output: Formatted context block with headers, citations, and numbers.
   • Connected to next stage: YES.

7. PROMPT CONSTRUCTION & LLM GENERATION
   • Function: generate_answer() [app/core/llm_engine.py:189]
   • Input: query, evidence (EvidenceBundle)
   • Execution:
     - Builds prompt injecting SYSTEM_PROMPT and evidence context_text.
     - Calls call_gemini_api(prompt, model_name="gemini-3.6-flash").
     - (Failover Guard): If Gemini API times out or fails, calls build_deterministic_briefing().
   • Output: Executive briefing markdown text with inline citations.
   • Connected to next stage: YES.

8. CITATION PACKAGING & FINAL RESPONSE
   • Function: run_query() [app/core/query_pipeline.py:66]
   • Execution:
     - Extracts distinct (title, year, page) tuples from evidence passages and SQL records.
     - Formats final JSON dictionary.
   • Output:
     {
       "query": "What is the total budget allocation for School Education in 2026-27?",
       "answer": "### 📋 Executive Summary\n...",
       "citations": [
         {"title": "AP Budget in Brief 2026-27", "financial_year": "2026-27", "page_number": 42, ...}
       ],
       "query_type": "sql",
       "retrieved_passages_count": 5,
       "sql_records_count": 1,
       "model_used": "gemini-3.6-flash"
     }
   • Connected to Frontend: YES.
```

### Execution Stage Summary & Failure Points:

| Stage | Method / Function | Input / Output | Status | Test Coverage |
|---|---|---|:---:|:---:|
| 1. API Route | `intelligence_query()` | Request JSON $\rightarrow$ Pipeline Call | Verified | Tested (`test_api_endpoints.py`) |
| 2. Query Routing | `route_query()` | Query String $\rightarrow$ Routing Dict | Verified | Tested (`test_search_pipeline.py`) |
| 3. SQL Retrieval | `get_department_allocation()` | Dept + Year $\rightarrow$ SQL Records | Verified | Tested (`test_search_pipeline.py`) |
| 4. Hybrid Retrieval | `hybrid_search()` | Vector + BM25 $\rightarrow$ 15 Candidates | Verified | Untested offline (Live DB required) |
| 5. Reranking | `rerank_candidates()` | 15 Candidates $\rightarrow$ 5 Reranked | **Bypassed** | Fails test in default configuration |
| 6. Evidence Packager | `retrieve_evidence()` | Candidates $\rightarrow$ `EvidenceBundle` | Verified | Tested (`test_retrieval_pipeline.py`) |
| 7. Context Builder | `get_context_text()` | Bundle $\rightarrow$ Formatted String | Verified | Tested (`test_retrieval_pipeline.py`) |
| 8. LLM Call | `call_gemini_api()` | Prompt $\rightarrow$ Generated Answer | Verified | Ad-hoc script (`test_gemini.py`) |
| 9. Provenance Output | `run_query()` | Bundle + Answer $\rightarrow$ API JSON | Verified | Untested offline |

---

# PART 4 — CRITICAL CONSISTENCY AND CLAIM VERIFICATION

Every technical claim in documentation was cross-referenced against the actual source code and file system:

| Dimension / Metric | Documented Claim | Verified Code / Runtime Reality | Discrepancy Analysis & Evidence |
|---|---|---|---|
| **Total Documents Processed** | 590 Publications | **780 PDF files on disk** | The documentation claims 590 publications. Disk inspection revealed 780 PDFs (2,522 MB) across 10 folders. 190 additional PDFs were downloaded via `ingest_additional_finance_docs.py` but never updated in documentation figures. |
| **Passage Chunks Indexed** | 48,000+ chunks (README) / 63,068 (index.html) | **~48,000–63,068 (Unverified dynamically)** | Documentation contradicts itself: `README.md:91` claims *"48,000+ Verified Sections"*, while `app/ui/index.html:7` claims *"63,068 passages indexed"*. |
| **SQL Metadata Records** | ~48,000+ rows (README) | **~220 structured financial records** | Documentation claims 48,000+ relational rows. `tests/test_sql_extracted.py:16` confirms only **220 records** exist in `financial_records`. Document chunks have 48k rows, but structured financial records are limited to 220 items. |
| **Embedding Model & Dims** | `BAAI/bge-base-en-v1.5`, 768-dim | **BAAI/bge-base-en-v1.5, 768-dim** | **Verified consistent.** `app/core/config.py:16` confirms 768-dim model. `app/db/init_db.py` confirms migration from earlier 384-dim `bge-small`. |
| **Chunk Size & Overlap** | 1000 char size / 200 overlap (README) | **2000 char size / 400 overlap (Code)** | Contradiction across 4 files: README claims 1000/200; `splitter.py:15` sets 2000/400; `chunker.py` sets 400/50; `.env` sets 500/100 (which is completely ignored by `config.py`). |
| **Cross-Encoder Reranker** | Active `ms-marco-MiniLM-L-6-v2` | **Disabled / Bypassed** | README claims active reranking. `config.py:21`, `.env`, and `render.yaml:21` set `USE_LOCAL_RERANKER=false`. `sentence-transformers` is missing from `requirements.txt`. Reranker is completely bypassed in production. |
| **LLM Generation Model** | Google Gemini 2.5 / 3.7 Flash | **gemini-3.6-flash / 2.5-flash** | Discrepancy: README claims 2.5/3.7; `config.py:25` sets `gemini-3.6-flash`; `render.yaml` sets `gemini-3.6-flash`; `.env.example` sets `gemini-2.5-flash`. |
| **LangGraph Workflow** | Agentic StateGraph pipeline | **Disconnected / Unused** | `requirements.txt:19` includes `langgraph`. `app/core/langgraph_workflow.py` implements a state graph, but it is **never imported by `app/main.py`**. The API uses `query_pipeline.py`. |
| **Reciprocal Rank Fusion** | RRF Hybrid Fusion | **Bypassed / Dead code** | README claims RRF fusion. `reciprocal_rank_fusion()` exists in `hybrid_search.py:34`, but is never invoked. Weaviate native hybrid scoring is used directly. |
| **Table-to-SQL Extractor** | Table-aware chunking to SQL | **Tabular pages dropped** | `splitter.py:47` detects tabular pages and routes them to `tabular_pages`, but the ingestion pipeline silently discards them without parsing them into `financial_records`. |
| **Evaluation Metrics** | Recall@K, MRR, Faithfulness | **0% Implemented** | Benchmark script claims retrieval metrics in docstring (`benchmark.py:5`), but only tests 12 regex query routing rules. |

---

# PART 5 — FINAL SCORING AND REPORT

### Final Scoring Summary Table

| Module | Weight | Completion % | Weighted Score | Status |
|---|---:|---:|---:|---|
| Ingestion and data acquisition | 10 | 86.4% | 8.64 | Strong implementation, some important gaps |
| Parsing and preprocessing | 8 | 80.0% | 6.40 | Strong implementation, some important gaps |
| Chunking and metadata management | 8 | 86.4% | 6.91 | Strong implementation, some important gaps |
| Embedding pipeline | 7 | 90.0% | 6.30 | Highly complete |
| Vector database and index management | 7 | 95.5% | 6.69 | Highly complete |
| Retrieval system | 14 | 83.3% | 11.66 | Strong implementation, some important gaps |
| Reranking and context construction | 8 | 83.3% | 6.66 | Strong implementation, some important gaps |
| LLM generation and prompt engineering | 10 | 89.3% | 8.93 | Strong implementation, some important gaps |
| Grounding, citations & hallucination control | 8 | 75.0% | 6.00 | Strong implementation, some important gaps |
| Evaluation framework | 12 | 6.3% | 0.76 | Early-stage implementation |
| Testing and reliability | 4 | 59.1% | 2.36 | Partially complete RAG implementation |
| Deployment, security & operational readiness | 4 | 82.1% | 3.28 | Strong implementation, some important gaps |
| **TOTAL** | **100** | — | **74.59% (~74.6%)** | **Functional system with meaningful missing components** |

### Three Separate Maturity Scores:
1. **Core RAG Implementation Completeness:** **84.5% / 100**  
   *The core RAG pipeline (crawling, ingestion, PyMuPDF extraction, Weaviate hybrid search, SQL engine, Gemini generation, and fallback briefing) is solidly implemented and functional. It is docked points for disconnected modules (LangGraph, RRF fusion), disabled reranking, and dropped tabular data.*
2. **Evaluation Maturity:** **6.3% / 100**  
   *Near non-existent. No standard RAG metrics (Recall@K, MRR, Faithfulness, Answer Relevance) are computed. Only 12 query router strings are tested.*
3. **Production Readiness:** **68.0% / 100**  
   *Deployment configs and health checks are well thought out, but `requirements.txt` has missing dependencies, unit tests fail offline due to unmocked database calls, and route handlers block synchronously.*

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

### Task Specification Details:

#### Task 1: Reranker Fix & Dependency Reconcile
- **What:** Add `sentence-transformers>=3.0.0` and `torch>=2.1.0` to `requirements.txt`. Set `USE_LOCAL_RERANKER=true` in `config.py` and `.env.example`.
- **Why:** Reconciles the documented claim that Cross-Encoder reranking is active; fixes the failing test `test_cross_encoder_reranker`.
- **Files:** `requirements.txt`, `app/core/config.py`, `.env.example`, `render.yaml`.
- **Verification:** Run `python -m unittest tests/test_retrieval_pipeline.py` — all 5 tests must pass.

#### Task 2: Ground-Truth Evaluation Suite
- **What:** Create a benchmark suite evaluating Recall@K, MRR, Faithfulness, and Answer Relevance.
- **Why:** Moves the project from an unverified prototype to an empirically evaluated, publication-grade RAG system.
- **Files:** `app/evaluation/benchmark_dataset.json`, `app/evaluation/evaluator.py`, `app/evaluation/run_eval.py`.
- **Verification:** Executing `python -m app.evaluation.run_eval` outputs a verifiable evaluation report showing Recall@5 $\ge 85\%$ and Faithfulness $\ge 90\%$.

#### Task 3: Inline Citation Parser & Attribution Filter
- **What:** Parse inline `[Source: <Title>, <Year>, Page <Page>]` citations from LLM output. Verify them against the retrieved evidence bundle. Only include verified cited chunks in the API `citations` JSON.
- **Why:** Eliminates misleading citations where all retrieved passages are labeled as evidence even if unused.
- **Files:** `app/core/llm_engine.py`.
- **Verification:** Query a specific scheme and verify that only the exact passage containing the scheme figure is returned in the API `citations` list.

#### Task 4: Connect or Remove LangGraph Workflow
- **What:** Either import and invoke `run_langgraph_query()` inside `app/main.py:intelligence_query` or remove `app/core/langgraph_workflow.py` and delete `langgraph` from `requirements.txt`.
- **Why:** Eliminates phantom architecture where unused dependencies inflate Docker image size and mislead reviewers.
- **Files:** `app/main.py` or `app/core/langgraph_workflow.py`, `requirements.txt`.
- **Verification:** `grep -rn "langgraph" app/` confirms either active execution in `app/main.py` or clean removal.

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
