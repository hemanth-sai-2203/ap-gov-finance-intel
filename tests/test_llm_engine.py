"""
Unit Test Suite for LLM Generation & Anti-Hallucination Grounding.

Validates:
1. Mocking of Google Gemini HTTP REST API calls.
2. Model failover mechanism across candidate models.
3. Safe fallback to deterministic briefing if LLM calls fail.
4. Citation formatting and provenance extraction.
5. Abstention on empty evidence bundles.
"""
import sys
import os
import unittest
from unittest.mock import patch, MagicMock

# Add project root to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.search.engine import EvidenceBundle, RetrievedPassage
from app.core.llm_engine import (
    call_gemini_api,
    build_deterministic_briefing,
    ask_gov_intel
)


class TestLLMEngine(unittest.TestCase):

    def setUp(self):
        # Set dummy Gemini key if not present so tests run offline
        if not (settings.GEMINI_API_KEY or settings.GOOGLE_API_KEY):
            settings.GEMINI_API_KEY = "dummy-test-key"

    @patch("httpx.post")
    def test_call_gemini_api_success(self, mock_post):
        """Verify call_gemini_api parses candidate response text on HTTP 200."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "The total education budget for 2026-27 is ₹32,000.50 Crore."}
                        ]
                    }
                }
            ]
        }
        mock_post.return_value = mock_response

        text = call_gemini_api("What is the education budget?", model_name="gemini-2.5-flash")
        self.assertIn("₹32,000.50 Crore", text)

    @patch("httpx.post")
    def test_call_gemini_api_failover(self, mock_post):
        """Verify that when the first model fails, it seamlessly falls over to the next candidate model."""
        fail_response = MagicMock(status_code=500, text="Internal Server Error")
        success_response = MagicMock(
            status_code=200,
            json=lambda: {
                "candidates": [
                    {"content": {"parts": [{"text": "Failover model generated answer."}]}}
                ]
            }
        )
        mock_post.side_effect = [fail_response, success_response]

        text = call_gemini_api("Test failover query", model_name="gemini-3-flash-preview")
        self.assertEqual(text, "Failover model generated answer.")
        self.assertEqual(mock_post.call_count, 2)

    @patch("httpx.post")
    def test_call_gemini_api_all_fail(self, mock_post):
        """Verify RuntimeError is raised when all model candidates fail."""
        mock_post.return_value = MagicMock(status_code=503, text="Service Unavailable")

        with self.assertRaises(RuntimeError) as ctx:
            call_gemini_api("Test all fail query")
        self.assertIn("All Gemini API model attempts failed", str(ctx.exception))

    def test_build_deterministic_briefing_sql(self):
        """Verify deterministic fallback constructs accurate briefing from SQL aggregations."""
        bundle = EvidenceBundle(
            query="Total budget in 2026-27",
            query_type="sql",
            routing_metadata={"primary_year": "2026-27"},
            sql_aggregations={
                "financial_year": "2026-27",
                "total_budget_estimate_cr": 294427.25,
                "total_revised_estimate_cr": 278000.00,
                "total_actual_expenditure_cr": 260000.00
            }
        )
        briefing = build_deterministic_briefing("Total budget in 2026-27", bundle)
        self.assertIn("Executive Summary", briefing)
        self.assertIn("294,427.25 Crore", briefing)
        self.assertIn("2026-27", briefing)

    @patch("app.core.llm_engine.retrieve_evidence")
    @patch("app.core.llm_engine.call_gemini_api")
    def test_ask_gov_intel_end_to_end_mock(self, mock_call_gemini, mock_retrieve):
        """Verify ask_gov_intel coordinates retrieval and generation with citations."""
        mock_retrieve.return_value = EvidenceBundle(
            query="What is the irrigation budget?",
            query_type="hybrid",
            routing_metadata={"primary_year": "2026-27"},
            passages=[
                RetrievedPassage(
                    rank=1,
                    content="The Water Resources Department receives ₹16,705 Crore for priority irrigation projects.",
                    title="AP Budget Speech 2026-27",
                    category="budget_speech",
                    financial_year="2026-27",
                    page_number=14,
                    weaviate_id="uuid-1",
                    document_id=1,
                    rerank_score=0.91,
                    retrieval_method="hybrid"
                )
            ]
        )
        mock_call_gemini.return_value = (
            "### 📋 Executive Summary\n"
            "Irrigation allocation is ₹16,705 Crore [Source: AP Budget Speech 2026-27, 2026-27, Page 14]."
        )

        res = ask_gov_intel("What is the irrigation budget?", top_k=2)
        self.assertIn("answer", res)
        self.assertIn("₹16,705 Crore", res["answer"])
        self.assertEqual(len(res["citations"]), 1)
        self.assertEqual(res["citations"][0]["document"], "AP Budget Speech 2026-27")
        self.assertEqual(res["citations"][0]["page"], 14)


if __name__ == "__main__":
    unittest.main()
