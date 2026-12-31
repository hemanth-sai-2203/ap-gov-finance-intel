# 03 — End-to-End Execution Verification

Execution trace of a representative query through the live system.

**Representative Query:**  
`"What is the total budget allocation for School Education in 2026-27?"`

---

## Detailed Step-by-Step Execution Trace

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

---

## Execution Stage Summary & Failure Points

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

# Phase 1 — Live Infrastructure and End-to-End Verification Update

**Verification date:** December 31, 2026
**External integrations:** Supabase PostgreSQL, Weaviate Cloud, Hugging Face embedding fallback, Gemini API
**Data protection:** No insert, update, delete, reset, recreate or re-ingestion operation was performed.

## Infrastructure status

| Component | Previous baseline | Current Phase 1 result | Status |
|---|---|---|---|
| PostgreSQL | Tenant unavailable | PostgreSQL 17.6 connected; 632 documents, 63068 chunks, 220 financial records | Verified working |
| Weaviate | HTTP 503 / presumed empty | Cluster healthy; configured collection `GovIntelDocument` exists; 65,653 objects | Verified working |
| Health endpoint | Degraded | 200; status healthy; database connected; vector 65,653 objects | Verified working |
| Dense embedding | Not live tested | Hugging Face returned 402; local SentenceTransformer fallback worked | Verified working through fallback |
| BM25 | Not live tested | 5 exact CBRO passages returned | Verified working |
| Hybrid | Not live tested | 15 candidates returned, 5 passed as evidence | Verified working |
| Gemini | Not live tested | Primary 3.6 timed out; flash-lite latest returned live 200 | Verified working through fallback |

## Live retrieval results

| Query | Backend | Count | Latency | Evidence sample |
|---|---|---:|---:|---|
| Comprehensive Budget Release Order CBRO G.O.MS.No.19 | BM25 | 5 | 3.936 s first cold probe | Page 1 G.O.MS.No.19 dated 09-04-2026 |
| Comprehensive Budget Release Order CBRO 2026-27 | Dense | 5 | 20.394 s cold | 768-dim local fallback retrieval |
| Comprehensive Budget Release Order CBRO 2026-27 | Hybrid | 5 | 3.342 s warm | 15 candidates, top 5 returned |

## Live API query results

| Test | HTTP | Query type | Passages | SQL records | Citations | Model | Latency | Verdict |
|---|---:|---|---:|---:|---:|---|---:|---|
| CBRO 2026-27 document question | 200 | hybrid | 5 | 0 | 4 | gemini-flash-lite-latest | 61.515 s | Grounded answer verified against pages 1, 2 and 4 |
| School Education 2026-27 structured question | 200 | sql | 5 | 2 | 5 | gemini-flash-lite-latest | 34.587 s | Partial: correct broad evidence but adjacent Higher Education SQL record |
| Indian Navy aircraft carrier Union Budget | 200 | sql | 5 | 0 | 4 | gemini-flash-lite-latest | 21.941 s | Partial abstention: answer abstains, but four unrelated citations remain |

## GraphQL and client assessment

No direct custom GraphQL query construction exists in project source. The application uses the Weaviate v4 collection API:

- `collection.query.hybrid`
- `collection.query.bm25`
- `collection.query.near_vector`
- `collection.aggregate.over_all`
- `collection.query.fetch_objects`

The configured client is `weaviate-client 4.23.0`. The installed 4.23.0 package still contains a GraphQL `/graphql` aggregate executor used by `aggregate.over_all`, and `/graphql` is therefore exercised by `/health`, `/api/diagnostics`, `/api/keepalive` and the retrieval benchmark count. Collection retrieval methods used in this live probe are v4 collection operations. GraphQL deprecation does not yet block retrieval, but health/aggregate calls still depend on legacy GraphQL.

---

# Phase 3A — Retrieval Baseline and Diagnostic Update

**Verification date:** December 31, 2026
**Mode:** Diagnostic only; no retrieval parameters, embedding models, collections or database records changed.

## Current retrieval baseline

The 2026-11-26 live benchmark remains historical. It is not used as a current quality claim:

| Config | Historical Hit@5 | Historical Recall@5 |
|---|---:|---:|
| BM25 only | 75.00% | 0.6875 |
| Dense only | 75.00% | 0.7500 |
| Native hybrid alpha 0.65 | 100.00% | 0.8750 |
| Hybrid + reranker | 62.50% | 0.6250 |

The inexpensive mock harness was run for all four configurations on 10 questions and 8 answerable queries. It validated harness plumbing only:

| Config | Mock Hit@5 | Mock Recall@5 |
|---|---:|---:|
| BM25 only | 100% | 0.8125 |
| Dense only | 100% | 0.8125 |
| Native hybrid | 100% | 0.8125 |
| Hybrid + reranker | 100% | 0.8125 |

The full live 32-run benchmark was not executed because this is an expensive Phase 3A diagnostic and no retrieval change is authorized.

## Dataset and category gap

- 10-query retrieval dataset: 8 answerable, 2 unanswerable.
- 50-query SQL/routing dataset: 44 answerable, 6 unanswerable, but no chunk UUID relevance labels.
- Dedicated contextual-mismatch dataset: 20 entries, 18 answerable, 2 unanswerable.
- Contextual dataset categories include department confusion, adjacent-year evidence, BE/RE/actual mismatch, scheme confusion, exact numerical evidence, missing evidence, ambiguous queries and multi-piece evidence.

## Live retrieval observations

Live Phase 2 smoke checks showed:

- CBRO 2026-27: 5 passages, correct G.O. evidence after category/narrative handling.
- School Education 2026-27: 1 isolated SQL record and 5 document passages.
- Indian Navy aircraft carrier: 0 passages and 0 citations through domain abstention.

These are smoke checks, not Recall@K, Precision@K or nDCG measurements.

## Embedding compatibility

The configured and fallback model name is `BAAI/bge-base-en-v1.5`, 768 dimensions. Existing Weaviate objects do not record model revision or whether their vectors came from the Hugging Face API or local SentenceTransformer fallback. Dense compatibility is therefore not proven. Hugging Face 402 was live-observed and local fallback was live-used.

## Highest-value Phase 3B work

1. Alpha sweep.
2. Candidate-pool sweep.
3. Metadata-aware contextual gates.
4. Query expansion A/B.
5. Dense/BM25 ablation by category.
6. Duplicate suppression.
7. Chunking experiment.
8. Contextual metadata experiment.
9. Reranker calibration.
10. Grounded abstention thresholds.

---

# Phase 3B — Controlled Retrieval Experiment Update

**Execution date:** December 31, 2026
**Mode:** Read-only live retrieval experiments; no collection, embedding, SQL or production-default changes.

## Method

An isolated runner at [scripts/phase3b_experiment_runner.py](../scripts/phase3b_experiment_runner.py) used the 20-entry contextual mismatch dataset. Relevance was measured by bounded proxy labels based on department, year, category, scheme, document title and answer-support text. This is not exact-chunk ground truth.

The full 20-query proxy baseline used hybrid alpha `0.65`, candidate pool `15`, top-k `10`, reranker off and query expansion on. Comparisons used the first 4 answerable entries with an identical sample baseline.

## Measured results

| Experiment | Hit@5 | Recall@5 | Precision@5 | Context FP@5 | Unsupported@5 | Mean latency |
|---|---:|---:|---:|---:|---:|---:|
| Sample baseline | 0.5000 | 0.5000 | 0.3000 | 2 | 14 | 1910.84 ms |
| Alpha 0.35 | 0.5000 | 0.5000 | 0.4500 | 0 | 11 | 1990.83 ms |
| Alpha 0.65 | 0.5000 | 0.5000 | 0.3000 | 2 | 14 | 1983.61 ms |
| Alpha 0.85 | 0.5000 | 0.5000 | 0.3000 | 3 | 14 | 1852.92 ms |
| Candidate pool 15 | 0.5000 | 0.5000 | 0.3000 | 2 | 14 | 1822.21 ms |
| Candidate pool 30 | 0.5000 | 0.5000 | 0.3000 | 2 | 14 | 2165.98 ms |
| Dense-only | 0.5000 | 0.5000 | 0.3000 | 3 | 14 | 2050.07 ms |
| BM25-only | 0.5000 | 0.5000 | 0.2000 | 0 | 16 | 211.31 ms |
| Hybrid 0.65 | 0.5000 | 0.5000 | 0.3000 | 2 | 14 | 2057.17 ms |
| Duplicate suppression | 0.5000 | 0.5000 | 0.3000 | 2 | 14 | 2125.29 ms |
| Expansion off | 0.5000 | 0.5000 | 0.3000 | 2 | 14 | 1963.75 ms |

## Interpretation

- Alpha 0.35 was the only bounded improvement in this sample: precision improved, contextual false positives fell, and unsupported evidence fell.
- The sample is too small to justify alpha promotion.
- Candidate pool 30 did not improve metrics and increased latency.
- BM25 was fastest but less precise in the sample.
- Exact duplicate suppression removed zero passages in the sample.
- Expansion on/off was tied.
- Reranking was not live-run in Phase 3B.
- Chunk-size and contextual-chunk experiments were not run because they require isolated indexing or vector regeneration, outside Phase 3B constraints.

## Artifact

Measured artifact: [phase3b_experiment_results_1798714327.json](../data/evaluation/results/phase3b_experiment_results_1798714327.json)

## Recommendation

Do not promote any parameter or reranker. Repeat alpha 0.35 and candidate-pool behavior on a 100+ exact-chunk/exact-value benchmark before production consideration..
