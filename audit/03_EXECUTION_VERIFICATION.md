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
