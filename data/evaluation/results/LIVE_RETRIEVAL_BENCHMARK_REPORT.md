# Phase 3 — Post-Optimization Live RAG Retrieval Benchmark Report

- **Execution Mode:** LIVE CLUSTER (Weaviate Cloud)
- **Cluster URL:** `https://phw8apc4sfujulscziscuq.c0.eu-central-1.aws.weaviate.cloud`
- **Index Name:** `GovIntelDocument` (65,653 indexed chunks)
- **Timestamp:** 2026-11-26T09:15:20.018924+00:00
- **Candidate Pool Size:** 30 | **Top-K:** 5
- **Evaluated Answerable Questions:** 8 (32 total experiment evaluations)
- **Separate Unanswerable Questions:** 2

## 1. Aggregate Quantitative Metrics Across Four Configurations

| Configuration | Alpha | Reranker | Hit Rate @ 5 | Mean Recall@5 | Mean Precision@5 | Mean MRR@10 | Mean nDCG@10 | Mean Latency (ms) | Median Latency (ms) |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **BM25 Only** | `0.0` | `False` | **75.00%** (6/8) | 0.6875 | 0.2000 | 0.5625 | 0.6116 | 353.0 ms | 366.0 ms |
| **Dense Only** | `1.0` | `False` | **75.00%** (6/8) | 0.7500 | 0.1750 | 0.5417 | 0.5952 | 6218.9 ms | 4320.3 ms |
| **Native Hybrid** | `0.65` | `False` | **100.00%** (8/8) | 0.8750 | 0.2250 | 0.6250 | 0.7202 | 11460.8 ms | 9756.8 ms |
| **Hybrid + Cross-Encoder** | `0.65` | `True` | **62.50%** (5/8) | 0.6250 | 0.1250 | 0.6250 | 0.6250 | 6541.6 ms | 5154.4 ms |

## 2. Latency Component Breakdown

| Configuration | Embedding Latency (ms) | Weaviate Retrieval (ms) | Reranker Latency (ms) | Total Mean Latency (ms) |
|---|:---:|:---:|:---:|:---:|
| **BM25 Only** | 0.0 ms | 295.4 ms | 0.0 ms | **353.0 ms** |
| **Dense Only** | 5138.6 ms | 1073.5 ms | 0.0 ms | **6218.9 ms** |
| **Native Hybrid** | 10545.6 ms | 833.5 ms | 0.0 ms | **11460.8 ms** |
| **Hybrid + Cross-Encoder** | 2435.1 ms | 1076.0 ms | 3027.9 ms | **6541.6 ms** |

> [!NOTE]
> **BM25 Dense Embedding Bypass (Phase 3 Optimization):** When `alpha == 0.0`, `embed_texts()` is short-circuited in `hybrid_search()`. Pure sparse keyword retrieval executes with 0.0 ms embedding overhead, saving ~2.2s of CPU computation per query.

## 3. Query-by-Query Detailed Performance Matrix

| Question ID | Category | Query Snippet | BM25 Only | Dense Only | Native Hybrid | Hybrid + Reranker |
|---|---|---|:---:|:---:|:---:|:---:|
| **AP-RET-001** | `policy_and_narrative` | What are the guidelines and government orders... | Rank #1 | Rank #1 | Rank #1 | Rank #1 |
| **AP-RET-002** | `department_scheme_specific` | How is the budget released for Centrally Spon... | Rank #2 | Rank #3 | Rank #3 | Rank #1 |
| **AP-RET-003** | `policy_and_narrative` | How is fiscal deficit defined under the Andhr... | Rank #2 | Rank #1 | Rank #2 | MISS |
| **AP-RET-004** | `policy_and_narrative` | What are the core public finance management p... | Rank #1 | MISS | Rank #3 | MISS |
| **AP-RET-005** | `exact_financial_figure` | What was the central share utilized for Jal J... | MISS | Rank #1 | Rank #1 | Rank #1 |
| **AP-RET-006** | `policy_and_narrative` | How many industrial clusters are planned acro... | MISS | Rank #2 | Rank #2 | Rank #1 |
| **AP-RET-007** | `exact_financial_figure` | What is the total budget estimate allocated f... | Rank #2 | MISS | Rank #3 | MISS |
| **AP-RET-008** | `typo_synonym_entity_resolution` | guidlines for CBRO and comprehnsive budgt rel... | Rank #1 | Rank #2 | Rank #1 | Rank #1 |

## 4. Query-Level Failure & Difficulty Analysis

- **AP-RET-003 ("How is fiscal deficit defined under the Andhra Pra..."):** Missed by Hybrid + Cross-Encoder.
- **AP-RET-004 ("What are the core public finance management princi..."):** Missed by Dense Only, Hybrid + Cross-Encoder.
- **AP-RET-005 ("What was the central share utilized for Jal Jeevan..."):** Missed by BM25 Only.
- **AP-RET-006 ("How many industrial clusters are planned across Ra..."):** Missed by BM25 Only.
- **AP-RET-007 ("What is the total budget estimate allocated for Sc..."):** Missed by Dense Only, Hybrid + Cross-Encoder.

## 5. Unanswerable Query Abstention Audit

| Question ID | Out-of-Scope Domain | Passages Retrieved | Max Match Score | Primary Metric Status |
|---|---|:---:|:---:|:---:|
| **AP-RET-009** | unanswerable_abstention | 5 | 0.6618 | Excluded from Recall/MRR |
| **AP-RET-010** | unanswerable_abstention | 5 | 0.7867 | Excluded from Recall/MRR |
