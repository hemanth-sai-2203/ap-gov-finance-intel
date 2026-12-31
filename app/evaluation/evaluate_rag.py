"""
Comprehensive RAG Evaluation Harness — AP Government Public Finance Intelligence Platform.

Executes quantitative retrieval benchmarking across 4 configurations:
1. BM25 only (alpha = 0.0, reranker = Disabled)
2. Dense vector only (alpha = 1.0, reranker = Disabled)
3. Native Weaviate Hybrid (alpha = 0.65, reranker = Disabled)
4. Hybrid + Cross-Encoder (alpha = 0.65, reranker = Enabled)

Evaluates:
- Hit Rate@5, Recall@5, Precision@5, MRR@10, binary nDCG@10
- Execution Latency (ms)
- Chunk-level UUID matching with document/page fallback
- Evaluated vs Unanswerable question separation
- Pure retrieval-only execution without Gemini LLM invocation

Outputs:
- JSON detailed run logs in data/evaluation/results/
- Markdown executive benchmark report
"""
import sys
import os
import json
import math
import re
import csv
import time
import argparse
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

# Add project root to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GROUNDED_BENCHMARK_FILE = os.path.join(PROJECT_ROOT, "data", "evaluation", "retrieval_benchmark_ground_truth.json")
LEGACY_BENCHMARK_FILE = os.path.join(PROJECT_ROOT, "data", "evaluation", "ground_truth_benchmark.json")
RESULTS_DIR = os.path.join(PROJECT_ROOT, "data", "evaluation", "results")

# Four distinct evaluation configurations
CONFIG_PRESETS = {
    "bm25_only": {
        "alpha": 0.0,
        "use_reranker": False,
        "candidate_pool_size": 30,
        "top_k": 5,
        "description": "Sparse BM25 Keyword Search (alpha=0.0, Reranker Disabled)"
    },
    "dense_only": {
        "alpha": 1.0,
        "use_reranker": False,
        "candidate_pool_size": 30,
        "top_k": 5,
        "description": "Dense Vector Search (alpha=1.0, Reranker Disabled)"
    },
    "native_hybrid": {
        "alpha": 0.65,
        "use_reranker": False,
        "candidate_pool_size": 30,
        "top_k": 5,
        "description": "Native Weaviate Hybrid (alpha=0.65, Reranker Disabled)"
    },
    "hybrid_reranker": {
        "alpha": 0.65,
        "use_reranker": True,
        "candidate_pool_size": 30,
        "top_k": 5,
        "description": "Native Hybrid + Cross-Encoder Reranker (alpha=0.65, Reranker Enabled)"
    },
    # Backward compatibility alias
    "baseline_hybrid": {
        "alpha": 0.65,
        "use_reranker": False,
        "candidate_pool_size": 30,
        "top_k": 5,
        "description": "Native Weaviate Hybrid Baseline (alpha=0.65, Reranker Disabled)"
    }
}


def calculate_mrr(rank: Optional[int]) -> float:
    """Computes Reciprocal Rank for first relevant result."""
    return 1.0 / rank if (rank and rank > 0) else 0.0


def calculate_ndcg(rank: Optional[int], k: int = 10) -> float:
    """Computes binary nDCG@K for single relevant target."""
    if not rank or rank > k:
        return 0.0
    return 1.0 / math.log2(rank + 1)


def extract_numbers_from_text(text: str) -> List[float]:
    """Extracts numerical financial values from text."""
    clean = re.sub(r'[₹,]', '', text)
    matches = re.findall(r'\b\d+(?:\.\d+)?\b', clean)
    numbers = []
    for m in matches:
        try:
            numbers.append(float(m))
        except ValueError:
            pass
    return numbers


class RAGEvaluator:

    def __init__(self, benchmark_path: Optional[str] = None, mock_mode: bool = False):
        if benchmark_path and os.path.exists(benchmark_path):
            self.benchmark_path = benchmark_path
        elif os.path.exists(GROUNDED_BENCHMARK_FILE):
            self.benchmark_path = GROUNDED_BENCHMARK_FILE
        elif os.path.exists(LEGACY_BENCHMARK_FILE):
            self.benchmark_path = LEGACY_BENCHMARK_FILE
        else:
            raise FileNotFoundError("No benchmark file found in data/evaluation/")

        self.mock_mode = mock_mode
        self.questions = self._load_benchmark()

    def _load_benchmark(self) -> List[Dict[str, Any]]:
        with open(self.benchmark_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def evaluate_retrieval_query(
        self,
        entry: Dict[str, Any],
        retrieved_passages: List[Dict[str, Any]],
        k: int = 5
    ) -> Dict[str, Any]:
        """
        Evaluates retrieval quality against ground-truth chunk IDs or document and page.

        Supports:
        - Chunk-level UUID matching (preferred when relevant_chunk_ids is present)
        - Document title and page number matching (fallback)
        - Explicit abstention for unanswerable / out-of-scope queries
        """
        is_answerable = entry.get("answerability_status") == "answerable"
        gt_chunk_ids = set(entry.get("relevant_chunk_ids") or [])
        target_doc = (entry.get("source_document") or "").lower().strip()
        target_page = entry.get("expected_page")

        # Phase 3C validated benchmarks must use exact chunk labels.
        # Entries with NEEDS_REVIEW, REJECTED or missing chunk IDs are
        # excluded rather than promoted through document/page fallback.
        if "validation_status" in entry:
            if entry.get("validation_status") != "VERIFIED":
                return {
                    "hit": None,
                    "first_relevant_rank": None,
                    "recall_at_k": None,
                    "precision_at_k": None,
                    "mrr": None,
                    "ndcg": None,
                    "evaluated": False,
                    "match_type": "skipped_unverified"
                }
            if is_answerable and not gt_chunk_ids:
                return {
                    "hit": None,
                    "first_relevant_rank": None,
                    "recall_at_k": None,
                    "precision_at_k": None,
                    "mrr": None,
                    "ndcg": None,
                    "evaluated": False,
                    "match_type": "skipped_missing_chunk_ground_truth"
                }

        if not is_answerable or (not gt_chunk_ids and not target_doc):
            return {
                "hit": None,
                "first_relevant_rank": None,
                "recall_at_k": None,
                "precision_at_k": None,
                "mrr": None,
                "ndcg": None,
                "evaluated": False,
                "match_type": "skipped_unanswerable"
            }

        hits = 0
        first_rank = None
        match_type = "none"

        for idx, p in enumerate(retrieved_passages[:10], start=1):
            p_chunk_id = p.get("weaviate_id") or p.get("chunk_id") or ""
            p_title = (p.get("title") or "").lower()
            p_page = p.get("page_number")

            is_relevant = False

            # 1. Exact chunk UUID matching if ground-truth chunk IDs are provided
            if gt_chunk_ids and p_chunk_id in gt_chunk_ids:
                is_relevant = True
                match_type = "chunk_uuid"
            # 2. Document title + page number matching fallback
            elif target_doc:
                target_base = os.path.basename(target_doc).lower()
                doc_matched = (
                    target_base in p_title or p_title in target_base or
                    target_doc in p_title or p_title in target_doc
                )
                page_matched = (target_page is None) or (p_page == target_page)
                if doc_matched and page_matched:
                    is_relevant = True
                    match_type = "doc_and_page"

            if is_relevant:
                if first_rank is None:
                    first_rank = idx
                if idx <= k:
                    hits += 1

        hit = hits > 0
        total_gt = len(gt_chunk_ids) if gt_chunk_ids else 1
        recall = min(1.0, float(hits) / float(total_gt))
        precision = float(hits) / float(k)
        mrr = calculate_mrr(first_rank)
        ndcg = calculate_ndcg(first_rank, k=10)

        return {
            "hit": hit,
            "first_relevant_rank": first_rank,
            "recall_at_k": recall,
            "precision_at_k": precision,
            "mrr": mrr,
            "ndcg": ndcg,
            "evaluated": True,
            "match_type": match_type if hit else "none"
        }

    def _simulate_mock_retrieval(
        self,
        entry: Dict[str, Any],
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Simulates deterministic mock retrieval results for offline test verification.
        Reflects structural differences among BM25, Dense, Hybrid, and Reranker.
        """
        is_answerable = entry.get("answerability_status") == "answerable"
        alpha = config.get("alpha", 0.65)
        use_reranker = config.get("use_reranker", False)
        top_k = config.get("top_k", 5)

        if not is_answerable:
            # Unanswerable query returns empty passages or unrelated noise
            return {
                "passages": [],
                "latency_ms": 12.5,
                "alpha": alpha,
                "reranker_used": use_reranker,
                "candidate_count": 0
            }

        gt_chunks = entry.get("relevant_chunk_ids", [])
        primary_chunk = gt_chunks[0] if gt_chunks else "mock-chunk-001"
        source_doc = entry.get("source_document") or "Official AP Document"
        expected_page = entry.get("expected_page") or 1
        excerpt = entry.get("ground_truth_excerpt") or entry.get("expected_answer") or ""

        target_passage = {
            "weaviate_id": primary_chunk,
            "document_id": 1,
            "chunk_index": 0,
            "title": source_doc,
            "category": entry.get("category", "general"),
            "financial_year": "2026-27",
            "page_number": expected_page,
            "content": excerpt,
            "score": 0.95,
            "retrieval_method": "mock"
        }

        distractor_passage = {
            "weaviate_id": f"distractor-{primary_chunk}",
            "document_id": 99,
            "chunk_index": 1,
            "title": "General Administrative Circular",
            "category": "circulars",
            "financial_year": "2026-27",
            "page_number": 99,
            "content": "Administrative procedures for state departments.",
            "score": 0.70,
            "retrieval_method": "mock"
        }

        # Simulate rank based on configuration:
        # - hybrid_reranker: target passage is ranked 1 (score 0.98)
        # - native_hybrid: target passage is ranked 1 or 2
        # - bm25_only: target passage ranked 1 if keyword match, else rank 2
        # - dense_only: target passage ranked 1 if semantic, rank 2 if typo query
        is_typo = entry.get("category") == "typo_synonym_entity_resolution"

        if use_reranker:
            target_passage["score"] = 0.98
            passages = [target_passage, distractor_passage]
            sim_latency = 48.0
        elif alpha == 0.0:  # BM25 only
            target_passage["score"] = 0.85
            passages = [target_passage, distractor_passage]
            sim_latency = 18.0
        elif alpha == 1.0:  # Dense only
            target_passage["score"] = 0.75 if is_typo else 0.88
            passages = [distractor_passage, target_passage] if is_typo else [target_passage, distractor_passage]
            sim_latency = 22.0
        else:  # Native Hybrid
            target_passage["score"] = 0.92
            passages = [target_passage, distractor_passage]
            sim_latency = 31.0

        for r_idx, p in enumerate(passages, start=1):
            p["rank"] = r_idx

        return {
            "passages": passages[:top_k],
            "latency_ms": sim_latency,
            "alpha": alpha,
            "reranker_used": use_reranker,
            "candidate_count": len(passages)
        }

    def run_benchmark(
        self,
        config_name: str = "native_hybrid",
        mode: str = "retrieval_only"
    ) -> Dict[str, Any]:
        """
        Executes benchmark evaluation across all dataset questions.

        Args:
            config_name: One of 'bm25_only', 'dense_only', 'native_hybrid', 'hybrid_reranker'
            mode: 'retrieval_only' (default) or 'end_to_end'
        """
        os.makedirs(RESULTS_DIR, exist_ok=True)

        config = CONFIG_PRESETS.get(config_name, CONFIG_PRESETS["native_hybrid"])
        results = []

        total_questions = len(self.questions)
        evaluated_count = 0
        unanswerable_count = 0
        total_hits = 0
        recalls = []
        precisions = []
        mrrs = []
        ndcgs = []
        latencies = []
        retrieval_errors = 0

        for q in self.questions:
            q_id = q["id"]
            query = q["query"]

            if self.mock_mode:
                ret_output = self._simulate_mock_retrieval(q, config)
                passages = ret_output.get("passages", [])
                latency = ret_output.get("latency_ms", 0.0)
            else:
                from app.search.engine import retrieve_passages_benchmark
                from app.search.vector_search import VectorSearchError
                try:
                    ret_output = retrieve_passages_benchmark(
                        query=query,
                        alpha=config["alpha"],
                        use_reranker=config["use_reranker"],
                        top_k=config["top_k"],
                        candidate_pool_size=config["candidate_pool_size"],
                        raise_on_error=True
                    )
                    passages = ret_output.get("passages", [])
                    latency = ret_output.get("latency_ms", 0.0)
                except VectorSearchError as err:
                    retrieval_errors += 1
                    passages = []
                    latency = 0.0
                    results.append({
                        "id": q_id,
                        "query": query,
                        "error": str(err),
                        "retrieval": {"hit": False, "evaluated": False, "error": str(err)},
                        "generation": {"faithfulness": "not_evaluated"}
                    })
                    continue

            latencies.append(latency)
            ret_metrics = self.evaluate_retrieval_query(q, passages, k=config["top_k"])

            if ret_metrics["evaluated"]:
                evaluated_count += 1
                if ret_metrics["hit"]:
                    total_hits += 1
                recalls.append(ret_metrics["recall_at_k"])
                precisions.append(ret_metrics["precision_at_k"])
                mrrs.append(ret_metrics["mrr"])
                ndcgs.append(ret_metrics["ndcg"])
            else:
                unanswerable_count += 1

            # In retrieval-only mode, generation metrics are explicitly not evaluated
            gen_metrics = {
                "faithfulness": "not_evaluated",
                "citation_precision": "not_evaluated",
                "numerical_correctness": "not_evaluated",
                "abstention_correct": "not_evaluated"
            }

            results.append({
                "id": q_id,
                "category": q.get("category", "general"),
                "query": query,
                "retrieved_count": len(passages),
                "latency_ms": latency,
                "retrieval": ret_metrics,
                "generation": gen_metrics
            })

        mean_recall = (sum(recalls) / len(recalls)) if recalls else 0.0
        mean_precision = (sum(precisions) / len(precisions)) if precisions else 0.0
        mean_mrr = (sum(mrrs) / len(mrrs)) if mrrs else 0.0
        mean_ndcg = (sum(ndcgs) / len(ndcgs)) if ndcgs else 0.0
        mean_latency = (sum(latencies) / len(latencies)) if latencies else 0.0
        hit_rate = (total_hits / evaluated_count) if evaluated_count else 0.0

        summary = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "config": config_name,
            "description": config.get("description", ""),
            "alpha": config["alpha"],
            "reranker_enabled": config["use_reranker"],
            "candidate_pool_size": config["candidate_pool_size"],
            "top_k": config["top_k"],
            "mode": mode,
            "mock_mode": self.mock_mode,
            "total_questions": total_questions,
            "evaluated_questions": evaluated_count,
            "unanswerable_questions": unanswerable_count,
            "retrieval_errors": retrieval_errors,
            "hit_rate_at_5": round(hit_rate, 4),
            "mean_recall_at_5": round(mean_recall, 4),
            "mean_precision_at_5": round(mean_precision, 4),
            "mean_mrr_at_10": round(mean_mrr, 4),
            "mean_ndcg_at_10": round(mean_ndcg, 4),
            "mean_latency_ms": round(mean_latency, 2),
            "generation_metrics_status": "not_evaluated"
        }

        # Write artifacts
        ts = int(time.time())
        json_path = os.path.join(RESULTS_DIR, f"eval_run_{config_name}_{ts}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({"summary": summary, "results": results}, f, indent=2)

        md_path = os.path.join(RESULTS_DIR, f"eval_report_{config_name}_{ts}.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(f"# Retrieval Evaluation Report — {config_name}\n\n")
            f.write(f"- **Timestamp:** {summary['timestamp']}\n")
            f.write(f"- **Configuration:** {config_name} (`alpha={summary['alpha']}`, `reranker={summary['reranker_enabled']}`)\n")
            f.write(f"- **Mode:** {'MOCK' if self.mock_mode else 'LIVE'} ({summary['mode']})\n")
            f.write(f"- **Total Questions:** {summary['total_questions']} (Evaluated: {summary['evaluated_questions']}, Unanswerable/Abstain: {summary['unanswerable_questions']})\n")
            f.write(f"- **Retrieval Errors:** {summary['retrieval_errors']}\n\n")
            f.write(f"## Quantitative Retrieval Metrics\n\n")
            f.write(f"| Metric | Score |\n|---|:---:|\n")
            f.write(f"| **Hit Rate @ 5** | {summary['hit_rate_at_5']:.2%} |\n")
            f.write(f"| **Recall @ 5** | {summary['mean_recall_at_5']:.4f} |\n")
            f.write(f"| **Precision @ 5** | {summary['mean_precision_at_5']:.4f} |\n")
            f.write(f"| **MRR @ 10** | {summary['mean_mrr_at_10']:.4f} |\n")
            f.write(f"| **nDCG @ 10** | {summary['mean_ndcg_at_10']:.4f} |\n")
            f.write(f"| **Mean Latency (ms)** | {summary['mean_latency_ms']:.2f} ms |\n\n")
            f.write(f"## Generation Metrics\n\n")
            f.write(f"- **Status:** `not_evaluated` (Retrieval-only evaluation phase)\n")

        return {"summary": summary, "json_path": json_path, "md_path": md_path}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AP Government Finance RAG Retrieval Benchmark Runner")
    parser.add_argument("--mock", action="store_true", default=True, help="Run in offline mock verification mode")
    parser.add_argument(
        "--config",
        choices=["bm25_only", "dense_only", "native_hybrid", "hybrid_reranker", "baseline_hybrid"],
        default="native_hybrid",
        help="Retrieval configuration preset"
    )
    parser.add_argument("--benchmark", default=None, help="Path to ground truth benchmark JSON")
    parser.add_argument("--mode", default="retrieval_only", choices=["retrieval_only", "end_to_end"])
    args = parser.parse_args()

    evaluator = RAGEvaluator(benchmark_path=args.benchmark, mock_mode=args.mock)
    result = evaluator.run_benchmark(config_name=args.config, mode=args.mode)

    print("\n" + "=" * 65)
    print(f"  RETRIEVAL BENCHMARK COMPLETE: {args.config}")
    print("=" * 65)
    for k, v in result["summary"].items():
        if isinstance(v, float):
            print(f"  {k:<32}: {v:.4f}")
        else:
            print(f"  {k:<32}: {v}")
    print(f"\nArtifacts saved to:\n  JSON: {result['json_path']}\n  Report: {result['md_path']}\n")
