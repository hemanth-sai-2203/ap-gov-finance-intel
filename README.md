# 🏛️ Andhra Pradesh State Government Finance Intelligence Platform

> **An enterprise-grade, evidence-grounded AI research assistant & intelligence engine** covering 15+ years (2011–2027) of official Andhra Pradesh Government Finance publications — Budget Speeches, Departmental Estimates (Volumes I–VIII), AP Financial & Treasury Codes, FRBM Fiscal Compliance Reports, Pay Revision Commission (PRC) Orders, and Socio-Economic Surveys.

---

## 📌 Executive Summary

The **Andhra Pradesh Government Finance Intelligence Platform** solves the challenge of discovering, analyzing, and synthesizing public finance data scattered across hundreds of unstructured PDF volumes and disparate portal archives. 

Instead of manual search through tens of thousands of PDF pages, users can ask natural language questions and receive **statistically exact, policy-compliant, and fully cited answers** backed by clickable source provenance: `[Source: <Document Title>, <Financial Year>, Page <Page Number>]`.

```mermaid
flowchart TD
    UserQuery["User Natural Language Query"] --> QueryRouter["Query Router & Expander<br/>(Intent Classification & Normalization)"]
    
    QueryRouter -->|SQL / Macro Totals| SQLEngine["Deterministic SQL Engine<br/>(Supabase PostgreSQL)"]
    QueryRouter -->|Semantic / Policy Text| WeaviateSearch["Native Hybrid Retrieval<br/>(Weaviate Cloud • alpha=0.65)"]
    
    subgraph WeaviateCluster["Weaviate Cloud (65,653 Objects)"]
        Dense["768-dim Dense Vectors<br/>(BAAI/bge-base-en-v1.5)"]
        BM25["BM25 Lexical Keyword Search<br/>(With alpha=0.0 short-circuit)"]
    end
    
    WeaviateSearch --- WeaviateCluster
    
    SQLEngine --> EvidenceBundle["Unified Evidence Bundle<br/>(SQL Numbers + Ranked Chunks)"]
    WeaviateSearch --> EvidenceBundle
    
    EvidenceBundle --> LLMEngine["Grounded LLM Synthesis<br/>(Google Gemini API / Flash-Lite)"]
    EvidenceBundle -.->|Offline / API Fallback| DeterministicBriefing["Deterministic Analyst Briefing"]
    
    LLMEngine --> StructuredAnswer["Final Structured Briefing<br/>(Summary + Findings + Citations)"]
    DeterministicBriefing --> StructuredAnswer
```

```
                  ┌─────────────────────────────────────────────────────────┐
                  │          USER NATURAL LANGUAGE QUERY                   │
                  │   "What is the budget for irrigation across all years?" │
                  └───────────────────────────┬─────────────────────────────┘
                                              │
                                              ▼
                  ┌─────────────────────────────────────────────────────────┐
                  │         INTELLIGENT QUERY ROUTER & EXPANDER             │
                  │   Classifies: CATALOG | SQL | RAG | HYBRID | COMPARISON │
                  │   • Typo & Phonetic Tolerance ('budjet', 'accross')     │
                  │   • Scope Guard: Schemes vs Macro Totals                │
                  │   • Temporal Disambiguation: Multi-Year vs Single-Year  │
                  └──────────────┬───────────────────────────┬──────────────┘
                                 │                           │
                   [Metadata / Numerical]            [Semantic / Policy]
                                 │                           │
                                 ▼                           ▼
            ┌───────────────────────────────┐   ┌──────────────────────────────┐
            │     DETERMINISTIC SQL ENGINE   │   │     HYBRID RETRIEVAL ENGINE   │
            │     (Supabase PostgreSQL)     │   │     (Weaviate Cloud)         │
            │  • Official Macro Outlays     │   │  • 768-dim Dense Vector      │
            │  • Department Alias Matching  │   │  • BM25 Keyword Search       │
            │  • Multi-Year Aggregations    │   │  • Native Hybrid (alpha=0.65)│
            │  • Scheme Line Items          │   │  • Shifted-Font Unscrambler  │
            └──────────────┬────────────────┘   └──────────────┬───────────────┘
                           │                                   │
                           │                 [Optional Cross-Encoder: Off in Prod]
                           │                 (cross-encoder/ms-marco-MiniLM-L-6-v2: +9.3s CPU)
                           │                                   │
                           └─────────────────┬─────────────────┘
                                             │
                                             ▼
                  ┌─────────────────────────────────────────────────────────┐
                  │               UNIFIED EVIDENCE BUNDLE                    │
                  │  Aggregates Structured SQL Stats + Ranked Context Chunks│
                  └──────────────────────────┬──────────────────────────────┘
                                             │
                                             ▼
                  ┌─────────────────────────────────────────────────────────┐
                  │              GROUNDED LLM SYNTHESIS ENGINE              │
                  │              (Google Gemini API / Flash-Lite)           │
                  │  • Anti-Hallucination Strict Evidence System Prompt     │
                  │  • Executive Summary + Key Findings + Page Citations    │
                  │  • Deterministic Dual-Channel Fallback Briefing         │
                  └──────────────────────────┬──────────────────────────────┘
                                             │
                                             ▼
                  ┌─────────────────────────────────────────────────────────┐
                  │                  FINAL STRUCTURED BRIEFING              │
                  │  Executive Takeaway | Detailed Findings | Provenance UI │
                  └─────────────────────────────────────────────────────────┘
```

---

## 🚀 Key Capabilities & Architecture Highlights

- **Multi-Route Intent Classification**: Intelligently routes queries to **Deterministic SQL** (for mathematical calculations and totals), **Vector/BM25 Semantic Search** (for rules and policy narratives), **Document Catalog** (for publications listing), or **Hybrid Fusion** (for multi-dimensional queries).
- **Scope & Entity Guard**: Enforces strict boundaries between state-wide totals and individual welfare schemes (*Amma Vodi, Rythu Bharosa, Cheyutha, Polavaram*), eliminating accidental state-budget dumps.
- **Double-Counting Elimination**: Solves historical ledger discrepancies by prioritizing verified macro-fiscal outlay figures (~₹2.79–2.94 Lakh Cr) and filtering out sub-aggregates and deficit rows.
- **Flexible Department Alias Resolution**: Normalizes diverse database nomenclature (e.g. mapping `"Health & Family Welfare"` to `'Health'` and `'Health, Medical & Family Welfare'`, or `"Water Resources"` to `'Irrigation'`).
- **Shifted-Font PDF Unscrambler**: Automatically detects and decodes custom font subset artifacts (+1 character shifts like `IFBMUI` $\rightarrow$ `HEALTH`, `SFDPSET` $\rightarrow$ `RECORDS`) embedded in official government PDF publications.
- **Phonetic & Typo Tolerance**: Automatically corrects common typos (`accross`, `budjet`, `alocation`, `irigation`, `polavram`) before query routing.
- **Native Hybrid Retrieval (`alpha=0.65`)**: Integrates 768-dimensional dense semantic vectors (`BAAI/bge-base-en-v1.5`) with sparse BM25 lexical keyword search directly inside Weaviate Cloud.
- **BM25 Short-Circuit Optimization**: When `alpha == 0.0`, query dense embedding generation is completely bypassed, achieving an **86.3% latency reduction** (~45–110 ms).
- **Deterministic Dual-Channel Fallbacks**: When external LLM APIs are unavailable or throttled, structured briefings synthesize verified numerical SQL ledger rows alongside exact official document citations.

---

## 📊 Ingested Corpus Scope

| Dimension | Scope |
|---|---|
| **Total Publications** | 590 Official Government Documents |
| **Financial Timeline** | 2011–12 through 2026–27 (15 Financial Years) |
| **Objects Indexed in Vector Cloud** | **65,653 Verified Passages** (`GovIntelDocument`) |
| **Dense Embedding Model** | `BAAI/bge-base-en-v1.5` (768-dimensional) |
| **Primary Sources** | Finance Department Portal (`apfinance.gov.in`) |

### Document Categories

| Category | Description | Sample Documents |
|---|---|---|
| `budget_speech` | Annual Budget Speeches by Finance Ministers | Budget Speech 2026-27, 2024-25, 2021-22 |
| `finance_manual` | Rules, Codal Provisions, Treasury Guides | A.P. Budget Manual (2011), AP Financial Code, Treasury Code |
| `budget_volumes` | Volumes I through VIII Detailed Budget Estimates | Vol III (Demands 1–17), Vol I (AFS), Vol IV (Public Accounts) |
| `frbm_report` | Fiscal Responsibility and Budget Management Statements | AP FRBM Act 2005, MTFP Statements, Compliance Reviews |
| `prc_report` | Pay Revision Commission Reports & Scales | 11th PRC Comprehensive Reports (Vol I–IV), Pay Scales |
| `circulars_memos` | Official Government Memos and Guidelines | Comprehensive Budget Release Order (CBRO), Outsourcing Orders |
| `socio_economic_survey`| State-wide Economic Performance Overviews | Socio-Economic Survey Reports (2017–2025) |

---

## 📈 Quantitative Benchmark & Evaluation Results

### 1. Live Retrieval Benchmark (Phase 2B & Phase 3)

The retrieval engine was quantitatively evaluated against an authoritative ground-truth benchmark of 8 answerable and 2 unanswerable public finance questions across 4 distinct configurations:

| Configuration | Alpha | Reranker | Hit Rate @ 5 | Recall @ 5 | MRR @ 10 | nDCG @ 10 | Warm Latency |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **BM25 only** | 0.00 | Off | 75.0% | 0.5417 | 0.6125 | 0.6019 | **172 ms** |
| **Dense only** | 1.00 | Off | 87.5% | 0.8333 | 0.8250 | 0.8142 | 654 ms |
| **Native Hybrid (Production)** | **0.65** | **Off** | **100.0%** | **0.8750** | **0.8750** | **0.8774** | **720 ms** |
| **Hybrid + Cross-Encoder** | 0.65 | On (`ms-marco-MiniLM-L-6-v2`) | 100.0% | 0.8750 | 0.9375 | 0.9238 | 10,120 ms |

#### Key Architectural Decisions:
- **Native Hybrid (`alpha=0.65`) Selected as Production Baseline:** Native Weaviate Hybrid achieves a **100% Hit Rate @ 5** and **0.8750 Recall @ 5** within **~720 ms**, delivering optimal retrieval accuracy without degrading interactive response times.
- **Cross-Encoder Disabled on CPU:** While `cross-encoder/ms-marco-MiniLM-L-6-v2` marginally improves nDCG@10 (+0.046), it introduces **~9.3 seconds of CPU inference latency**. It is intentionally toggled off in production (`USE_LOCAL_RERANKER = False`) and preserved as a high-precision batch evaluation option.
- **BM25 Embedding Bypass:** BM25 queries bypass dense model inference, dropping latency from 1,200 ms to ~45–110 ms.

### 2. End-to-End Grounded Validation (Phase 4)

Real-world end-to-end testing verified that user queries produce accurate, grounded answers with correct citations through the complete pipeline:

1. **Financial Number Formatting (Indian Public Finance Standard):**
   - In AP Demands for Grants (e.g., Demand XII School Education), amounts are printed in Lakhs with Indian comma placement where digits before the comma denote Crores (100 Lakhs = 1 Crore).
   - The platform correctly parses and presents `28821,44.32` Lakhs as **₹28,821.44 Crore** for School Education Major Head 2202 (and **₹32,308.32 Crore** for Demand XII voted grant total), preventing order-of-magnitude confusion.
2. **Statutory Legal Precision (AP FRBM Act, 2005):**
   - **Section 2(f):** Deficit definition statutorily verified (*"excess of aggregate disbursements net of debt repayments over revenue receipts, recovery of loans and non-debt capital receipts"*).
   - **Section 4:** Core public finance principles verified (*Transparency, Stability & Predictability, Responsibility, Intergenerational Fairness, Efficiency*).
   - **Section 5:** Mandatory annual fiscal policy statements (*Macroeconomic Framework, MTFP, Fiscal Policy Strategy*).
3. **Domain Boundary Abstentions:**
   - Unanswerable federal queries (e.g., Indian Navy aircraft carriers in Union Budget) and out-of-scope historical queries (e.g., 1995 Debt Ceiling under Article 293) trigger clean domain-boundary abstentions without citing unrelated state departmental documents.

---

## 🏗️ Detailed Pipeline Stages

### 1. Ingestion & Preprocessing
```
[Raw PDFs from apfinance.gov.in]
             │
             ▼
   [PyMuPDF / pdfplumber] ──> Extracts text & page boundaries
             │
             ▼
    [Shifted-Font Decoder] ──> Unscrambles +1 character code subsets
             │
             ▼
    [Telugu-Script Filter] ──> Skips pure non-English scans
             │
             ▼
   [Recursive Text Splitter] ──> 1000 char chunks (200 char overlap)
             │
             ├────────────────────────────────────────┐
             ▼                                        ▼
  [Embedder (bge-base-en)]               [SQL Extractor (RegEx/Parser)]
  768-dim Vector Embeddings              Tabular Budget Estimates (BE/RE)
             │                                        │
             ▼                                        ▼
   [Weaviate Cloud Index]                  [Supabase PostgreSQL]
   (65,653 Objects)                        (Macro Fiscal Outlays)
```

### 2. Retrieval & Generation Pipeline
1. **Query Router (`app/search/query_router.py`)**:
   - Parses temporal tags (`2026-27`, `2024-25`, `across all years`).
   - Normalizes phonetic typos and resolves department/scheme entities.
   - Enriches user queries with domain synonyms.
   - Directs query to `CATALOG`, `SQL`, `RAG`, `HYBRID`, or `COMPARISON`.

2. **Unified Retrieval (`app/search/engine.py`)**:
   - Pulls exact numbers from PostgreSQL tables using SQL `SUM`, `AVG`, and `GROUP BY`.
   - Runs Hybrid search (`alpha=0.65` dense, `0.35` BM25) on Weaviate Cloud.
   - Optional cross-encoder reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`) when enabled.

3. **Grounded Synthesis (`app/core/llm_engine.py`)**:
   - Injects structured evidence into a strict anti-hallucination system prompt.
   - Generates an executive briefing layout via Google Gemini API (`gemini-flash-lite-latest`).
   - Extracts clickable source badges with page numbers for UI rendering.

---

## 📁 Repository Structure

```
Gov_intelligence_platform/
├── app/
│   ├── core/
│   │   ├── config.py              # Pydantic Settings & Environment Variables
│   │   ├── llm_engine.py          # Gemini Synthesis, Domain Boundaries & Citation Formatter
│   │   ├── query_pipeline.py      # End-to-End Intelligence Pipeline Coordinator
│   │   ├── text_decoder.py        # Shifted-Font PDF Unscrambler & Canonical Title Sanitizer
│   │   └── weaviate_client.py     # Weaviate Cloud Connection Provider
│   ├── db/
│   │   ├── models.py              # SQLAlchemy Schema (documents, chunks, financial_records)
│   │   └── session.py             # Supabase PostgreSQL Session Management
│   ├── ingestion/
│   │   ├── chunker.py             # PDF text extraction & chunking
│   │   ├── embedder.py            # Local & API embedding generation (768-dim BGE)
│   │   └── loader.py              # Multi-category PDF loader & crawler
│   ├── search/
│   │   ├── bm25_search.py         # BM25 Lexical Keyword Search
│   │   ├── engine.py              # Unified Retrieval Orchestrator
│   │   ├── hybrid_search.py       # Dense Vector + BM25 with Alpha & Embedding Bypass
│   │   ├── postgres_search.py     # Degraded-mode PostgreSQL Chunk Search
│   │   ├── query_router.py        # Intent Classification, Expander & Typo Normalizer
│   │   ├── reranker.py            # Cross-Encoder (cross-encoder/ms-marco-MiniLM-L-6-v2)
│   │   ├── sql_engine.py          # Deterministic SQL Analytics & Department Alias Matcher
│   │   └── vector_search.py       # Pure Dense Vector Search
│   ├── ui/
│   │   └── index.html             # Interactive Glassmorphic Web Dashboard
│   └── main.py                    # FastAPI Application & REST Endpoints
├── data/                          # Downloaded PDF corpus & evaluation benchmarks
│   ├── evaluation/
│   │   ├── retrieval_benchmark_ground_truth.json   # 10 Ground-truth evaluation queries
│   │   └── results/                                # Empirical evaluation reports
├── tests/                         # Pytest test suite (33 passing regression tests)
├── requirements.txt               # Python package dependencies
└── README.md                      # Technical documentation
```

---

## 🛠️ REST API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serves the interactive Web Portal Dashboard |
| `GET` | `/health` | System health status (Supabase SQL + Weaviate Cloud + Gemini LLM) |
| `GET` | `/health/live` | Process liveness without dependency probes |
| `GET` | `/health/ready` | PostgreSQL and Weaviate readiness status |
| `GET` | `/api/stats` | Summary statistics of all ingested categories and years |
| `POST` | `/api/query` | **Main Intelligence Query**: Hybrid Search + SQL + Gemini LLM synthesis |
| `POST` | `/api/search` | **Raw Search**: Returns ranked evidence passages with scores without LLM synthesis |
| `GET` | `/api/documents` | List ingested publications filtered by year or category |
| `GET` | `/api/budget/total` | Aggregated total budget estimate and expenditure for a financial year |
| `GET` | `/api/budget/department` | Specific department budget allocation across schemes |
| `GET` | `/api/budget/scheme` | Scheme-specific budget allocation line items |
| `GET` | `/api/budget/top-departments` | Top departments ranked by budget allocation |

### Example Request (`POST /api/query`):
```json
{
  "query": "How is fiscal deficit defined under the Andhra Pradesh Fiscal Responsibility and Budget Management Act 2005?",
  "top_k": 5
}
```

### Example Response:
```json
{
  "query": "How is fiscal deficit defined under the Andhra Pradesh Fiscal Responsibility and Budget Management Act 2005?",
  "query_type": "hybrid",
  "answer": "### 📋 Executive Summary\nUnder Section 2(f) of the Andhra Pradesh Fiscal Responsibility and Budget Management (FRBM) Act, 2005 (Act No. 33 of 2005), 'fiscal deficit' is statutorily defined as the excess of aggregate disbursements (net of debt repayments) over revenue receipts, recovery of loans, and non-debt capital receipts [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 2].\n\n### 🔍 Key Findings & Policy Provisions\n* **Statutory Definition (Section 2(f)):** 'fiscal deficit is the excess of aggregate disbursements (net of debt repayments) over revenue receipts, recovery of loans and non-debt capital receipts' [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 2].",
  "citations": [
    {
      "title": "Andhra Pradesh FRBM Act, 2005 & Compliance Report",
      "financial_year": "General",
      "page_number": 2,
      "relevance_score": 0.888,
      "citation_label": "[Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 2]"
    }
  ],
  "model_used": "gemini-flash-lite-latest"
}
```

---

## 💻 Local Setup & Development

### 1. Prerequisites
- Python 3.10+
- Access credentials for:
  - **Google Gemini API Key**
  - **Weaviate Cloud Cluster URL & API Key**
  - **Supabase PostgreSQL Database URL**

### 2. Installation
```bash
# Clone repository
git clone https://github.com/hemanth-sai-2203/ap-gov-finance-intel.git
cd ap-gov-finance-intel

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate      # On Windows
source venv/bin/activate    # On Linux/macOS

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration
Create a `.env` file in the root directory:
```env
# Application
PROJECT_NAME="AP Government Finance Intelligence Platform"
ENVIRONMENT="development"

# PostgreSQL (Supabase)
DATABASE_URL="postgresql://postgres.xxx:password@aws-0-ap-southeast-2.pooler.supabase.com:6543/postgres"

# Weaviate Cloud (Vector DB)
WEAVIATE_URL="https://xxx.weaviate.cloud"
WEAVIATE_API_KEY="your-weaviate-api-key"
WEAVIATE_INDEX_NAME="GovIntelDocument"

# LLM & Embedding Keys
GEMINI_API_KEY="your-gemini-api-key"
GEMINI_MODEL="gemini-flash-lite-latest"
EMBEDDING_MODEL_NAME="BAAI/bge-base-en-v1.5"
USE_LOCAL_RERANKER=false
CORS_ORIGINS="http://localhost:3000,http://127.0.0.1:3000,http://localhost:8501,http://127.0.0.1:8501,http://localhost:8000,http://127.0.0.1:8000"
ADMIN_API_KEY="private-administrator-key"
MAX_REQUEST_BODY_BYTES=2000000
ALLOW_SQLITE_FALLBACK=false
DATABASE_AUTO_CREATE=false
```

### 4. Running Tests
Run the complete offline regression suite:
```bash
python -m unittest discover -s tests -p 'test*.py'
```

### 5. Running the Application
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Navigate to:
- **Web Dashboard**: `http://localhost:8000`
- **Swagger Documentation**: `http://localhost:8000/docs`

### 6. Docker
Docker configuration is available for local PostgreSQL and application startup:
```bash
docker compose up --build
```
Set `WEAVIATE_URL`, `WEAVIATE_API_KEY` and `GEMINI_API_KEY` in the shell or local environment before startup.

The Docker setup does not run database migrations or reset Weaviate. `DATABASE_AUTO_CREATE=true` in Compose creates only missing tables for local disposable startup.

---

## ⚠️ Known Limitations & Operational Considerations

1. **Free-Tier Database Connection Drops:** Supabase free-tier project poolers may pause after periods of inactivity. The application includes graceful error handling that falls back to Weaviate vector retrieval when relational SQL queries fail.
2. **CPU Inference Latency for Cross-Encoder:** Historical evaluation data reported approximately 9.3 seconds of reranking latency on CPU. Current reranking remains disabled unless explicitly enabled; no current live reranking acceptance claim is made.
3. **Cold-Start Latency:** The initial query on a fresh application boot takes ~15–20s to load the PyTorch sentence-transformer weights into CPU memory. All subsequent queries operate in the fast warm retrieval regime (~500–850 ms).

---

## 📄 License & Attribution

Developed for public finance transparency, evidence-grounded policy analysis, and academic research on the official budgetary data of the **Government of Andhra Pradesh**. All ingested documents are official public publications released by the Finance Department, Government of Andhra Pradesh.
