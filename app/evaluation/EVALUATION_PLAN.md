# RAG Evaluation Architecture and Implementation Plan — AP Government Finance Intelligence

This document specifies the technical design, metric definitions, evaluation protocols, and runner architecture for quantitative evaluation of the AP Government Public Finance Intelligence Platform.

---

## 1. Evaluation Architecture Overview

```mermaid
flowchart TD
    Dataset["Benchmark Dataset (50 Questions)<br/>data/evaluation/ground_truth_benchmark.json"] --> Runner["Evaluation Runner<br/>app/evaluation/evaluate_rag.py"]
    
    subgraph RetrievalConfigs ["Retrieval Comparison Matrix"]
        A["Config A: Sparse BM25 (alpha=0.0)"]
        B["Config B: Dense Vector (alpha=1.0)"]
        C["Config C: Baseline Native Hybrid (alpha=0.5)"]
        D["Config D: Hybrid + Cross-Encoder Reranker"]
    end
    
    Runner --> RetrievalConfigs
    RetrievalConfigs --> RetEval["Retrieval Evaluator<br/>Recall@5, Precision@5, MRR@10, nDCG@10, Hit Rate"]
    
    subgraph GenerationPipeline ["Generation & Grounding Evaluator"]
        Gen["LLM Generator (Gemini 2.5 Flash / Fallback)"]
        Faith["Faithfulness / Groundedness Judge"]
        AnsCorr["Answer Correctness Evaluator"]
        CitVal["Citation Precision & Coverage Verifier"]
        NumVal["Deterministic Numerical Checker"]
        AbstVal["Abstention Classifier"]
    end
    
    RetEval --> Gen
    Gen --> GenerationPipeline
    
    GenerationPipeline --> Results["Reproducible Output Artifacts<br/>JSON, CSV, and Markdown Report"]
```

---

## 2. Metric Formulations and Definitions

### A. Retrieval Metrics

| Metric | Formulation | Description & Objective |
|---|---|---|
| **Recall@K** | $\frac{|\text{Relevant} \cap \text{Retrieved@K}|}{|\text{Relevant}|}$ | Measures the platform's ability to find all official pages/documents containing ground truth evidence within Top-K. Target: $\ge 0.85$ at $K=5$. |
| **Precision@K** | $\frac{|\text{Relevant} \cap \text{Retrieved@K}|}{K}$ | Fraction of retrieved passages in Top-K that are genuinely relevant to the query. Target: $\ge 0.60$ at $K=5$. |
| **MRR@10** | $\frac{1}{\|Q\|} \sum_{i=1}^{\|Q\|} \frac{1}{\text{rank}_i}$ | Mean Reciprocal Rank of the first relevant document. Measures how close to rank 1 the most relevant passage appears. Target: $\ge 0.80$. |
| **nDCG@10** | $\frac{\text{DCG@10}}{\text{IDCG@10}}$ | Normalized Discounted Cumulative Gain with graded relevance ($rel \in \{0, 1, 2\}$) penalizing relevant items appearing lower in the rank list. Target: $\ge 0.82$. |
| **Hit Rate@5** | $\frac{1}{\|Q\|} \sum \mathbb{I}(\text{hits} > 0)$ | Proportion of queries where at least one ground-truth relevant passage was retrieved in Top-5. Target: $\ge 0.95$. |

### B. Generation and Grounding Metrics

| Metric | Method | Description |
|---|---|---|
| **Answer Correctness** | LLM-as-a-judge / Ragas | Semantic and factual similarity between generated answer and ground-truth answer on a 0.0 to 1.0 scale. |
| **Faithfulness (Groundedness)** | Claim decomposition | Decomposes generated answer into atomic factual propositions and verifies whether each proposition is logically entailed by the retrieved context. |
| **Answer Relevance** | Embedding / LLM judge | Assesses whether the response directly addresses the query without irrelevant digressions or evasions. |
| **Citation Precision** | Regex + Context Cross-Check | Percentage of inline citations `[Source: Doc, FY, Page X]` whose cited document and page are actually present in the retrieved passages. |
| **Citation Coverage** | Claim parsing | Percentage of factual statements in the answer that are accompanied by an inline citation. |
| **Abstention Accuracy** | Classification | Measures whether out-of-scope/unanswerable questions (Category 6) are cleanly refused rather than hallucinated. |
| **Financial Numerical Correctness** | Deterministic Regex Parser | Extracts rupee/crore figures and verifies exact equality ($\pm 0.00$ tolerance) against verified SQL and budget tables. |

---

## 3. Retrieval Comparison Matrix

To establish experimental justification before altering the retrieval architecture, the runner tests 4 configurations:

1. **Config A: Sparse BM25 Only** (`alpha = 0.0`)
   - Tests purely lexical matching of scheme names, heads of account, and statutory codes.
2. **Config B: Dense Vector Only** (`alpha = 1.0`)
   - Tests semantic similarity using `BAAI/bge-base-en-v1.5` embeddings (768 dimensions).
3. **Config C: Baseline Native Weaviate Hybrid** (`alpha = 0.5`)
   - Current system baseline combining vector distance and BM25 token frequencies natively in Weaviate Cloud.
4. **Config D: Hybrid + Cross-Encoder Reranker** (`USE_LOCAL_RERANKER = True`)
   - Candidate pool of 30 passages retrieved via hybrid search and re-ranked using `cross-encoder/ms-marco-MiniLM-L-6-v2` down to Top-5.

---

## 4. Runner Architecture (`app/evaluation/evaluate_rag.py`)

The evaluation script is organized into modular classes:

1. `BenchmarkDataLoader`: Loads `data/evaluation/ground_truth_benchmark.json` and filters by category or verification status.
2. `RetrievalEvaluator`: Executes queries across Configs A–D, calculates Recall@K, Precision@K, MRR, nDCG, and Hit Rate.
3. `GenerationEvaluator`: Generates answers using `app.core.llm_engine`, performs deterministic citation and numerical checks, and computes faithfulness scores.
4. `ReportGenerator`: Saves results in three formats:
   - JSON: `data/evaluation/results/eval_run_<timestamp>.json`
   - CSV: `data/evaluation/results/eval_summary_<timestamp>.csv`
   - Markdown: `data/evaluation/results/eval_report_<timestamp>.md`

---

## 5. Execution Workflow

When executed, the runner will run in two modes:
1. **Offline Mock Mode (`--mock`)**: Uses mock retrieval and mock LLM responses to verify evaluation pipelines without incurring API costs or requiring live credentials.
2. **Live Benchmark Mode (`--live`)**: Connects to active Weaviate Cloud and Gemini API, running the full 50-question suite across the 4 retrieval configurations.
