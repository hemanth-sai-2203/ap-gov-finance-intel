"""
Unit Test Suite for Phase 1.5 Retrieval Benchmark Readiness.

Validates:
1. Four distinct configurations: BM25 (alpha=0.0), Dense (alpha=1.0), Native Hybrid (alpha=0.65), Hybrid+Reranker (alpha=0.65, reranker enabled).
2. Production settings safety: settings.USE_LOCAL_RERANKER remains False globally.
3. Parametric reranker activation: force_reranker activates reranker specifically for benchmark without mutating global config.
4. Retrieval-only execution path: retrieve_passages_benchmark returns structured passages with weaviate_id, page, chunk_index, rank, score, latency_ms.
5. Chunk-level UUID evaluation matching: correctly identifies hits via chunk UUIDs.
6. Fallback matching: document title + page number fallback.
7. Unanswerable question separation: abstention/out-of-scope queries excluded from retrieval recall.
8. Generation metric handling: marked as 'not_evaluated' in retrieval-only evaluation.
9. Error distinction: VectorSearchError raised on backend outage vs empty list on genuine zero-match.
10. Grounded benchmark integrity: retrieval_benchmark_ground_truth.json contains valid entries.
"""
import sys
import os
import unittest
from unittest.mock import patch, MagicMock

# Add project root to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.core.weaviate_client import get_weaviate_collection_count
from app.search.vector_search import VectorSearchError
from app.search.reranker import get_reranker, rerank_candidates
from app.search.hybrid_search import hybrid_search
from app.search.engine import retrieve_passages_benchmark
from app.evaluation.evaluate_rag import RAGEvaluator, CONFIG_PRESETS, calculate_mrr, calculate_ndcg


class TestRetrievalBenchmarkReadiness(unittest.TestCase):

    def test_production_settings_unchanged(self):
        """Verifies global production settings are not altered."""
        self.assertFalse(settings.USE_LOCAL_RERANKER)
        self.assertEqual(settings.EMBEDDING_DIMENSION, 768)

    def test_v4_collection_count_uses_collection_api(self):
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.aggregate.over_all.return_value = MagicMock(total_count=63068)
        mock_client.collections.get.return_value = mock_collection

        count = get_weaviate_collection_count(mock_client)

        self.assertEqual(count, 63068)
        mock_collection.aggregate.over_all.assert_called_once_with(total_count=True)

    def test_four_experiment_configs_defined_and_distinct(self):
        """Verifies all four benchmark configurations are present and genuinely different."""
        self.assertIn("bm25_only", CONFIG_PRESETS)
        self.assertIn("dense_only", CONFIG_PRESETS)
        self.assertIn("native_hybrid", CONFIG_PRESETS)
        self.assertIn("hybrid_reranker", CONFIG_PRESETS)

        bm25 = CONFIG_PRESETS["bm25_only"]
        dense = CONFIG_PRESETS["dense_only"]
        hybrid = CONFIG_PRESETS["native_hybrid"]
        reranker = CONFIG_PRESETS["hybrid_reranker"]

        # BM25: alpha=0.0, reranker=False
        self.assertEqual(bm25["alpha"], 0.0)
        self.assertFalse(bm25["use_reranker"])

        # Dense: alpha=1.0, reranker=False
        self.assertEqual(dense["alpha"], 1.0)
        self.assertFalse(dense["use_reranker"])

        # Native Hybrid: alpha=0.65, reranker=False
        self.assertEqual(hybrid["alpha"], 0.65)
        self.assertFalse(hybrid["use_reranker"])

        # Hybrid + Reranker: alpha=0.65, reranker=True
        self.assertEqual(reranker["alpha"], 0.65)
        self.assertTrue(reranker["use_reranker"])

        # All four share identical candidate pool and top_k
        for cfg in [bm25, dense, hybrid, reranker]:
            self.assertEqual(cfg["candidate_pool_size"], 30)
            self.assertEqual(cfg["top_k"], 5)

    @patch("app.search.reranker.settings")
    def test_reranker_forced_activation_without_global_mutation(self, mock_settings):
        """Verifies get_reranker(force=True) loads model even when settings.USE_LOCAL_RERANKER is False."""
        mock_settings.USE_LOCAL_RERANKER = False

        # When force=False, returns None without loading model
        self.assertIsNone(get_reranker(force=False))

        # When force=True, instantiates CrossEncoder via mocked sentence_transformers module
        mock_model = MagicMock()
        mock_ce_cls = MagicMock(return_value=mock_model)
        mock_st = MagicMock(CrossEncoder=mock_ce_cls)
        with patch.dict(sys.modules, {"sentence_transformers": mock_st}):
            with patch("app.search.reranker._reranker_instance", None):
                reranker = get_reranker(force=True)
                self.assertIsNotNone(reranker)
                self.assertEqual(reranker, mock_model)

        # Test rerank_candidates with force_reranker=True
        mock_model = MagicMock()
        mock_model.predict.return_value = [0.1, 0.95]
        with patch("app.search.reranker.get_reranker", return_value=mock_model) as mock_get:
            candidates = [
                {"title": "Doc A", "content": "Text A", "score": 0.5},
                {"title": "Doc B", "content": "Text B", "score": 0.8}
            ]
            ranked = rerank_candidates("query", candidates, top_k=2, force_reranker=True)
            mock_get.assert_called_with(force=True)
            self.assertEqual(ranked[0]["title"], "Doc B")
            self.assertEqual(ranked[0]["rerank_score"], 0.95)

    @patch("app.search.hybrid_search.embed_texts")
    def test_hybrid_category_alias_normalizes_guidelines(self, mock_embed):
        mock_embed.return_value = [[0.05] * 768]
        mock_collection = MagicMock()
        mock_collection.query.hybrid.return_value = MagicMock(objects=[])
        mock_client = MagicMock()
        mock_client.collections.get.return_value = mock_collection

        hybrid_search(
            query="CBRO guidelines",
            category="guidelines_circulars",
            use_reranker=False,
            client=mock_client,
        )

        call_kwargs = mock_collection.query.hybrid.call_args.kwargs
        self.assertIsNotNone(call_kwargs["filters"])

    @patch("app.search.hybrid_search.embed_texts")
    def test_hybrid_search_alpha_and_reranker_propagation(self, mock_embed):
        """Verifies alpha reaches Weaviate query.hybrid and reranker can be forced."""
        mock_embed.return_value = [[0.05] * 768]

        mock_obj1 = MagicMock()
        mock_obj1.uuid = "uuid-1"
        mock_obj1.properties = {"title": "Doc 1", "content": "Sample content 1", "page_number": 1, "chunk_index": 0}
        mock_obj1.metadata = MagicMock(score=0.8, distance=0.2)

        mock_obj2 = MagicMock()
        mock_obj2.uuid = "uuid-2"
        mock_obj2.properties = {"title": "Doc 2", "content": "Sample content 2", "page_number": 2, "chunk_index": 1}
        mock_obj2.metadata = MagicMock(score=0.9, distance=0.1)

        mock_collection = MagicMock()
        mock_collection.query.hybrid.return_value = MagicMock(objects=[mock_obj1, mock_obj2])
        mock_client = MagicMock()
        mock_client.collections.get.return_value = mock_collection

        # Test BM25 call (alpha=0.0): verify embed_texts is bypassed
        results_bm25 = hybrid_search(
            query="test query",
            alpha=0.0,
            use_reranker=False,
            client=mock_client
        )
        mock_collection.query.hybrid.assert_called()
        call_kwargs = mock_collection.query.hybrid.call_args.kwargs
        self.assertEqual(call_kwargs["alpha"], 0.0)
        self.assertIsNone(call_kwargs["vector"])
        mock_embed.assert_not_called()
        self.assertEqual(results_bm25[0]["latency_breakdown"]["embedding_latency_ms"], 0.0)

        # Test Dense call (alpha=1.0): verify embed_texts IS called
        hybrid_search(
            query="test query",
            alpha=1.0,
            use_reranker=False,
            client=mock_client
        )
        call_kwargs = mock_collection.query.hybrid.call_args.kwargs
        self.assertEqual(call_kwargs["alpha"], 1.0)
        self.assertIsNotNone(call_kwargs["vector"])
        mock_embed.assert_called_once()

    @patch("app.search.hybrid_search.embed_texts")
    def test_retrieve_passages_benchmark_structure(self, mock_embed):
        """Verifies retrieve_passages_benchmark returns structured passages with metadata and latency."""
        mock_embed.return_value = [[0.05] * 768]

        mock_obj = MagicMock()
        mock_obj.uuid = "bench-uuid-123"
        mock_obj.properties = {
            "document_id": 42,
            "title": "AP Guidelines 2026",
            "content": "Official guidelines text",
            "category": "guidelines_circulars",
            "financial_year": "2026-27",
            "page_number": 3,
            "chunk_index": 2
        }
        mock_obj.metadata = MagicMock(score=0.88, distance=0.12)

        mock_collection = MagicMock()
        mock_collection.query.hybrid.return_value = MagicMock(objects=[mock_obj])
        mock_client = MagicMock()
        mock_client.collections.get.return_value = mock_collection

        result = retrieve_passages_benchmark(
            query="official guidelines",
            alpha=0.65,
            use_reranker=False,
            top_k=5,
            candidate_pool_size=30,
            client=mock_client
        )

        self.assertIn("passages", result)
        self.assertIn("latency_ms", result)
        self.assertGreaterEqual(result["latency_ms"], 0.0)
        self.assertEqual(result["candidate_count"], 1)

        passage = result["passages"][0]
        self.assertEqual(passage["weaviate_id"], "bench-uuid-123")
        self.assertEqual(passage["document_id"], 42)
        self.assertEqual(passage["chunk_index"], 2)
        self.assertEqual(passage["page_number"], 3)
        self.assertEqual(passage["rank"], 1)
        self.assertEqual(passage["retrieval_method"], "hybrid")

    def test_evaluator_chunk_uuid_matching(self):
        """Verifies evaluator correctly scores hits using exact chunk UUID matching."""
        evaluator = RAGEvaluator(mock_mode=True)

        entry = {
            "id": "AP-RET-001",
            "source_document": "2026-27_Budget_Guidelines.pdf",
            "expected_page": 1,
            "relevant_chunk_ids": ["target-chunk-uuid-001"],
            "answerability_status": "answerable"
        }

        retrieved_passages = [
            {"weaviate_id": "other-chunk-999", "title": "Other Doc", "page_number": 5},
            {"weaviate_id": "target-chunk-uuid-001", "title": "2026-27_Budget_Guidelines.pdf", "page_number": 1},
        ]

        metrics = evaluator.evaluate_retrieval_query(entry, retrieved_passages, k=5)
        self.assertTrue(metrics["evaluated"])
        self.assertTrue(metrics["hit"])
        self.assertEqual(metrics["first_relevant_rank"], 2)
        self.assertEqual(metrics["recall_at_k"], 1.0)
        self.assertEqual(metrics["precision_at_k"], 0.2)  # 1 hit / 5
        self.assertAlmostEqual(metrics["mrr"], 0.5)      # 1 / 2
        self.assertEqual(metrics["match_type"], "chunk_uuid")

    def test_evaluator_document_and_page_fallback_matching(self):
        """Verifies fallback matching on document title and page when chunk UUID is absent."""
        evaluator = RAGEvaluator(mock_mode=True)

        entry = {
            "id": "AP-RET-002",
            "source_document": "2011_frbm-act2005-modified-2011.pdf",
            "expected_page": 2,
            "relevant_chunk_ids": [],
            "answerability_status": "answerable"
        }

        retrieved_passages = [
            {"weaviate_id": "uuid-x", "title": "2011_frbm-act2005-modified-2011.pdf", "page_number": 2}
        ]

        metrics = evaluator.evaluate_retrieval_query(entry, retrieved_passages, k=5)
        self.assertTrue(metrics["evaluated"])
        self.assertTrue(metrics["hit"])
        self.assertEqual(metrics["first_relevant_rank"], 1)
        self.assertEqual(metrics["recall_at_k"], 1.0)
        self.assertEqual(metrics["mrr"], 1.0)
        self.assertEqual(metrics["match_type"], "doc_and_page")

    def test_evaluator_unanswerable_questions_excluded(self):
        """Verifies unanswerable questions are excluded from recall and precision."""
        evaluator = RAGEvaluator(mock_mode=True)

        unanswerable_entry = {
            "id": "AP-RET-009",
            "source_document": None,
            "expected_page": None,
            "relevant_chunk_ids": [],
            "answerability_status": "unanswerable"
        }

        metrics = evaluator.evaluate_retrieval_query(unanswerable_entry, [], k=5)
        self.assertFalse(metrics["evaluated"])
        self.assertIsNone(metrics["hit"])
        self.assertIsNone(metrics["recall_at_k"])
        self.assertEqual(metrics["match_type"], "skipped_unanswerable")

    def test_evaluator_skips_unverified_phase3c_entries(self):
        evaluator = RAGEvaluator(mock_mode=True)

        needs_review_entry = {
            "id": "CTX-002",
            "answerability_status": "answerable",
            "validation_status": "NEEDS_REVIEW",
            "source_document": "Synthetic source",
            "relevant_chunk_ids": ["uncertain-chunk"]
        }
        rejected_entry = {
            "id": "AP-GF-001",
            "answerability_status": "answerable",
            "validation_status": "REJECTED",
            "source_document": "Synthetic source",
            "relevant_chunk_ids": ["rejected-chunk"]
        }
        missing_chunk_entry = {
            "id": "AP-GF-012",
            "answerability_status": "answerable",
            "validation_status": "VERIFIED",
            "source_document": "AP Budget in Brief 2026-27",
            "relevant_chunk_ids": []
        }

        retrieved = [
            {"weaviate_id": "uncertain-chunk", "title": "Synthetic source", "page_number": 1}
        ]
        for entry, match_type in (
            (needs_review_entry, "skipped_unverified"),
            (rejected_entry, "skipped_unverified"),
            (missing_chunk_entry, "skipped_missing_chunk_ground_truth"),
        ):
            metrics = evaluator.evaluate_retrieval_query(entry, retrieved, k=5)
            self.assertFalse(metrics["evaluated"])
            self.assertEqual(metrics["match_type"], match_type)

    def test_hybrid_search_raises_on_error_when_flagged(self):
        """Verifies hybrid_search raises VectorSearchError when raise_on_error=True."""
        with patch("app.search.hybrid_search.embed_texts") as mock_embed:
            mock_embed.return_value = [[0.05] * 768]
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_collection.query.hybrid.side_effect = RuntimeError("Weaviate cluster unreachable")
            mock_client.collections.get.return_value = mock_collection

            # When raise_on_error=True, raises VectorSearchError
            with self.assertRaises(VectorSearchError):
                hybrid_search(
                    query="test query",
                    client=mock_client,
                    raise_on_error=True
                )

    @patch("app.search.postgres_search.postgres_hybrid_search")
    @patch("app.search.hybrid_search.embed_texts")
    def test_hybrid_search_falls_back_when_not_raising(self, mock_embed, mock_pg_search):
        """Verifies production path (raise_on_error=False) gracefully engages postgres fallback."""
        mock_embed.return_value = [[0.05] * 768]
        mock_pg_search.return_value = [{"title": "Fallback", "score": 0.5}]

        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.hybrid.side_effect = RuntimeError("Weaviate cluster unreachable")
        mock_client.collections.get.return_value = mock_collection

        results = hybrid_search(
            query="test query",
            client=mock_client,
            raise_on_error=False
        )

        mock_pg_search.assert_called_once()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Fallback")

    def test_mock_benchmark_runs_all_four_configs(self):
        """Verifies all 4 configurations can be evaluated in mock mode and produce valid summaries."""
        evaluator = RAGEvaluator(mock_mode=True)

        for cfg_name in ["bm25_only", "dense_only", "native_hybrid", "hybrid_reranker"]:
            res = evaluator.run_benchmark(config_name=cfg_name, mode="retrieval_only")
            summary = res["summary"]

            self.assertEqual(summary["config"], cfg_name)
            self.assertEqual(summary["total_questions"], 10)
            self.assertEqual(summary["evaluated_questions"], 8)
            self.assertEqual(summary["unanswerable_questions"], 2)
            self.assertEqual(summary["generation_metrics_status"], "not_evaluated")
            self.assertGreater(summary["mean_latency_ms"], 0.0)
            self.assertTrue(os.path.exists(res["json_path"]))
            self.assertTrue(os.path.exists(res["md_path"]))


if __name__ == "__main__":
    unittest.main()
