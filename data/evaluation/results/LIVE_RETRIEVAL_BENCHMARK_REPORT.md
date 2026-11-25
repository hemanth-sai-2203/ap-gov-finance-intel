# Phase 2B — Live RAG Retrieval Benchmark Report

- **Execution Mode:** LIVE CLUSTER (Weaviate Cloud)
- **Cluster URL:** `https://phw8apc4sfujulscziscuq.c0.eu-central-1.aws.weaviate.cloud`
- **Index Name:** `GovIntelDocument` (65,653 indexed chunks)
- **Timestamp:** 2026-11-25T17:39:51.376813+00:00
- **Candidate Pool Size:** 30 | **Top-K:** 5
- **Evaluated Answerable Questions:** 8 (32 total experiment evaluations)
- **Separate Unanswerable Questions:** 2

## 1. Aggregate Quantitative Metrics Across Four Configurations

| Configuration | Alpha | Reranker | Hit Rate @ 5 | Mean Recall@5 | Mean Precision@5 | Mean MRR@10 | Mean nDCG@10 | Mean Latency (ms) | Median Latency (ms) |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **BM25 Only** | `0.0` | `False` | **50.00%** (4/8) | 0.4375 | 0.1000 | 0.4375 | 0.4539 | 6613.6 ms | 6368.7 ms |
| **Dense Only** | `1.0` | `False` | **50.00%** (4/8) | 0.5714 | 0.1143 | 0.3690 | 0.4187 | 5601.9 ms | 5150.3 ms |
| **Native Hybrid** | `0.65` | `False` | **62.50%** (5/8) | 0.5625 | 0.1250 | 0.3750 | 0.4365 | 8316.9 ms | 7683.7 ms |
| **Hybrid + Cross-Encoder** | `0.65` | `True` | **62.50%** (5/8) | 0.6250 | 0.1250 | 0.6250 | 0.6250 | 15405.9 ms | 14537.1 ms |

## 2. Latency Component Breakdown

| Configuration | Embedding Latency (ms) | Weaviate Retrieval (ms) | Reranker Latency (ms) | Total Mean Latency (ms) |
|---|:---:|:---:|:---:|:---:|
| **BM25 Only** | 2245.9 ms | 1981.0 ms | 0.0 ms | **6613.6 ms** |
| **Dense Only** | 1664.5 ms | 1645.2 ms | 0.0 ms | **5601.9 ms** |
| **Native Hybrid** | 2815.9 ms | 1531.1 ms | 0.0 ms | **8316.9 ms** |
| **Hybrid + Cross-Encoder** | 1835.4 ms | 1615.4 ms | 9257.8 ms | **15405.9 ms** |

> [!NOTE]
> **BM25 Dense Embedding Overhead:** BM25-only (`alpha=0.0`) calls `embed_texts()` upfront, incurring ~150-300ms of CPU embedding latency even though dense vectors have zero weight in sparse ranking.

## 3. Query-by-Query Detailed Performance Matrix

| Question ID | Category | Query Snippet | BM25 Only | Dense Only | Native Hybrid | Hybrid + Reranker |
|---|---|---|:---:|:---:|:---:|:---:|
| **AP-RET-001** | `policy_and_narrative` | What are the guidelines and government orders... | Rank #1 | Rank #1 | Rank #1 | Rank #1 |
| **AP-RET-002** | `department_scheme_specific` | How is the budget released for Centrally Spon... | Rank #1 | Rank #3 | Rank #2 | Rank #1 |
| **AP-RET-003** | `policy_and_narrative` | How is fiscal deficit defined under the Andhr... | MISS | MISS | MISS | MISS |
| **AP-RET-004** | `policy_and_narrative` | What are the core public finance management p... | MISS | MISS | MISS | MISS |
| **AP-RET-005** | `exact_financial_figure` | What was the central share utilized for Jal J... | MISS | Rank #1 | Rank #1 | Rank #1 |
| **AP-RET-006** | `policy_and_narrative` | How many industrial clusters are planned acro... | MISS | Rank #4 | Rank #4 | Rank #1 |
| **AP-RET-007** | `exact_financial_figure` | What is the total budget estimate allocated f... | Rank #2 | MISS | Rank #4 | MISS |
| **AP-RET-008** | `typo_synonym_entity_resolution` | guidlines for CBRO and comprehnsive budgt rel... | Rank #1 | ERROR | MISS | Rank #1 |

## 4. Query-Level Failure & Difficulty Analysis

- **AP-RET-003 ("How is fiscal deficit defined under the Andhra Pra..."):** Missed by BM25 Only, Dense Only, Native Hybrid, Hybrid + Cross-Encoder.
- **AP-RET-004 ("What are the core public finance management princi..."):** Missed by BM25 Only, Dense Only, Native Hybrid, Hybrid + Cross-Encoder.
- **AP-RET-005 ("What was the central share utilized for Jal Jeevan..."):** Missed by BM25 Only.
- **AP-RET-006 ("How many industrial clusters are planned across Ra..."):** Missed by BM25 Only.
- **AP-RET-007 ("What is the total budget estimate allocated for Sc..."):** Missed by Dense Only, Hybrid + Cross-Encoder.
- **AP-RET-008 ("guidlines for CBRO and comprehnsive budgt release ..."):** Missed by Dense Only, Native Hybrid.

## 5. Unanswerable Query Abstention Audit

| Question ID | Out-of-Scope Domain | Passages Retrieved | Max Match Score | Primary Metric Status |
|---|---|:---:|:---:|:---:|
| **AP-RET-009** | unanswerable_abstention | 5 | 0.6618 | Excluded from Recall/MRR |
| **AP-RET-010** | unanswerable_abstention | 5 | 0.7867 | Excluded from Recall/MRR |
