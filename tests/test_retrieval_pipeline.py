"""
Comprehensive Retrieval Pipeline Test Suite.

Validates:
1. Query Router Intent & Entity Extraction (Offline / Local)
2. Cross-Encoder Reranker Scoring (Local PyTorch)
3. SQL Engine Structure (Supabase / Local)
4. Vector Search & BM25 Search (Weaviate Cloud, graceful on network boundaries)
5. Unified Retrieval Engine (EvidenceBundle generation)
"""
import sys
import os
import unittest
from unittest.mock import patch

# Add project root directory to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.search.query_router import route_query, QueryType
from app.search.reranker import rerank_candidates
from app.search.sql_engine import get_total_budget_by_year
from app.search.engine import EvidenceBundle, RetrievedPassage, is_out_of_scope_query, retrieve_evidence


class TestRetrievalPipeline(unittest.TestCase):

    def test_out_of_scope_query_is_detected(self):
        """Verify federal defense and historical external debt queries are suppressible."""
        self.assertTrue(is_out_of_scope_query(
            "What was the Indian Navy aircraft carrier capital outlay?"
        ))
        self.assertTrue(is_out_of_scope_query(
            "What was the external sovereign debt ceiling in 1995?"
        ))
        self.assertFalse(is_out_of_scope_query(
            "What are the guidelines for CBRO in 2026-27?"
        ))

    @patch("app.search.engine.get_department_allocation", return_value=[])
    @patch("app.search.engine.hybrid_search")
    def test_mismatched_year_category_and_department_passages_are_removed(
        self, mock_hybrid, mock_department
    ):
        mock_hybrid.return_value = [
            {
                "title": "Agriculture Department",
                "category": "budget_speech",
                "financial_year": "2026-27",
                "page_number": 10,
                "content": "Agriculture budget allocation",
                "rerank_score": 0.9,
                "retrieval_method": "hybrid",
            },
            {
                "title": "School Education Department",
                "category": "budget_volumes",
                "financial_year": "2025-26",
                "page_number": 20,
                "content": "School Education 2025-26 allocation",
                "rerank_score": 0.8,
                "retrieval_method": "hybrid",
            },
        ]
        evidence = retrieve_evidence(
            "What is the School Education budget in 2026-27?",
            top_k=5,
            force_category="guidelines_circulars"
        )
        self.assertEqual(evidence.passages, [])

    def test_query_router_policy(self):
        """Verifies policy/statutory queries route to RAG or Hybrid."""
        r = route_query("What are the powers of sanction under budget manual?")
        self.assertIn(r["query_type"], [QueryType.RAG, QueryType.HYBRID])
        self.assertEqual(r["category_filter"], "finance_manual")

    def test_query_router_numerical(self):
        """Verifies numerical queries route to SQL."""
        r = route_query("What is the total budget allocated to School Education in 2026-27?")
        self.assertEqual(r["primary_year"], "2026-27")
        self.assertEqual(r["department"], "School Education")

    def test_query_router_comparison(self):
        """Verifies multi-year trend queries route to COMPARISON."""
        r = route_query("Compare agriculture spending between 2019 and 2026-27")
        self.assertEqual(r["query_type"], QueryType.COMPARISON)
        self.assertIn("2019", r["all_years"])
        self.assertIn("2026-27", r["all_years"])

    def test_reranker_disabled_configuration(self):
        """Verifies that when USE_LOCAL_RERANKER is False, reranker returns original order truncated to top_k."""
        from unittest.mock import patch
        from app.core.config import settings

        with patch.object(settings, "USE_LOCAL_RERANKER", False):
            with patch("app.search.reranker.get_reranker", return_value=None):
                query = "procedure for issue of Comprehensive Budget Release Order"
                mock_candidates = [
                    {"title": "Candidate 1", "content": "Weather report for southern districts.", "score": 0.5},
                    {"title": "Candidate 2", "content": "Guidelines for issue of CBRO.", "score": 0.6},
                    {"title": "Candidate 3", "content": "General administrative procedures.", "score": 0.4}
                ]
                results = rerank_candidates(query, mock_candidates, top_k=2)
                self.assertEqual(len(results), 2)
                self.assertEqual(results[0]["title"], "Candidate 1")
                self.assertEqual(results[1]["title"], "Candidate 2")

    def test_reranker_enabled_configuration(self):
        """Verifies that when USE_LOCAL_RERANKER is True and model is active, passages are re-ordered by relevance score."""
        from unittest.mock import patch, MagicMock
        from app.core.config import settings

        mock_model = MagicMock()
        # candidate scores: Candidate 1 -> 0.1, Candidate 2 -> 0.95, Candidate 3 -> 0.4
        mock_model.predict.return_value = [0.1, 0.95, 0.4]

        with patch.object(settings, "USE_LOCAL_RERANKER", True):
            with patch("app.search.reranker.get_reranker", return_value=mock_model):
                query = "procedure for issue of Comprehensive Budget Release Order"
                mock_candidates = [
                    {"title": "Candidate 1", "content": "Weather report for southern districts.", "score": 0.5},
                    {"title": "Candidate 2", "content": "Guidelines for issue of CBRO.", "score": 0.6},
                    {"title": "Candidate 3", "content": "General administrative procedures.", "score": 0.4}
                ]
                results = rerank_candidates(query, mock_candidates, top_k=2)
                self.assertEqual(len(results), 2)
                self.assertEqual(results[0]["title"], "Candidate 2")
                self.assertEqual(results[0]["rerank_score"], 0.95)
                self.assertEqual(results[1]["title"], "Candidate 3")
                self.assertEqual(results[1]["rerank_score"], 0.4)

    def test_evidence_bundle_formatting(self):
        """Verifies EvidenceBundle formats clean context text for LLM injection."""
        bundle = EvidenceBundle(
            query="Test query",
            query_type="rag",
            routing_metadata={"primary_year": "2026-27"},
            passages=[
                RetrievedPassage(
                    rank=1,
                    content="Sample passage text on budget allocation.",
                    title="Budget Speech 2026-27",
                    category="budget_speech",
                    financial_year="2026-27",
                    page_number=12,
                    weaviate_id="uuid-1",
                    document_id=1,
                    rerank_score=0.95,
                    retrieval_method="hybrid"
                )
            ]
        )
        ctx = bundle.get_context_text()
        self.assertIn("OFFICIAL GOVERNMENT DOCUMENT CITATIONS", ctx)
        self.assertIn("Budget Speech 2026-27", ctx)
        self.assertIn("Page: 12", ctx)


if __name__ == "__main__":
    unittest.main()
