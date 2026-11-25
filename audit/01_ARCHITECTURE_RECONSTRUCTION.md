# 01 — Architecture Reconstruction

## Verified End-to-End Data Flow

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

## Mermaid Architecture Diagram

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

## Component Inventory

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
