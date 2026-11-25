# 04 — Critical Consistency and Claim Verification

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
