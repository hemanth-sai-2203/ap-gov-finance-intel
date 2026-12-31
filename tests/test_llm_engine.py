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
import httpx
from unittest.mock import patch, MagicMock

# Add project root to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.search.engine import EvidenceBundle, RetrievedPassage
from app.core.llm_engine import (
    call_gemini_api,
    build_deterministic_briefing,
    ask_gov_intel,
    filter_supported_citations,
    generate_answer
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

    @patch("httpx.post")
    def test_gemini_candidate_order_and_timeout_exhaustion(self, mock_post):
        """Verify candidate order and bounded timeout exhaustion."""
        mock_post.side_effect = httpx.TimeoutException("timeout")
        with self.assertRaises(RuntimeError):
            call_gemini_api("Test timeout query", model_name="gemini-3.6-flash")
        urls = [call.args[0] for call in mock_post.call_args_list]
        self.assertIn("gemini-flash-lite-latest", urls[0])
        self.assertIn("gemini-flash-latest", urls[1])
        self.assertIn("gemini-3.6-flash", urls[2])
        self.assertEqual(mock_post.call_count, 5)
        for call in mock_post.call_args_list:
            self.assertEqual(call.kwargs["timeout"], 12.0)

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

    def test_actual_expenditure_survives_sql_context_and_deterministic_output(self):
        """Verify BE, RE and actual expenditure survive EvidenceBundle formatting."""
        bundle = EvidenceBundle(
            query="What was the School Education expenditure?",
            query_type="sql",
            routing_metadata={"primary_year": "2025-26"},
            sql_records=[{
                "financial_year": "2025-26",
                "department": "School Education",
                "scheme_name": "General Departmental Allocation",
                "budget_estimate_cr": 29500.0,
                "revised_estimate_cr": 28500.0,
                "actual_expenditure_cr": 26100.25,
            }]
        )
        context = bundle.get_context_text()
        self.assertIn("29500.0", context)
        self.assertIn("28500.0", context)
        self.assertIn("26100.25", context)

        briefing = build_deterministic_briefing(bundle.query, bundle)
        self.assertIn("29,500.00", briefing)
        self.assertIn("28,500.00", briefing)
        self.assertIn("26,100.25", briefing)

    def test_supported_citation_filter_removes_unreferenced_citations(self):
        """Verify citation packaging excludes sources not named in the generated answer."""
        citations = [
            {
                "title": "CBRO Circular",
                "financial_year": "2026-27",
                "page": 1,
                "citation_label": "[Source: CBRO Circular, 2026-27, Page 1]"
            },
            {
                "title": "Industries & Commerce",
                "financial_year": "2026-27",
                "page": 78,
                "citation_label": "[Source: Industries & Commerce, 2026-27, Page 78]"
            }
        ]
        filtered = filter_supported_citations(
            "G.O.MS.No.19 was issued [Source: CBRO Circular, 2026-27, Page 1]",
            citations
        )
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["title"], "CBRO Circular")

    def test_sql_citation_supports_exact_re_and_act_values(self):
        """Verify BE, RE and actual-expenditure values can support SQL citations."""
        citation = {
            "title": "SpeechEnglish",
            "financial_year": "2025-26",
            "page_number": "SQL Data",
            "citation_label": "[Source: School Education Financial Record, 2025-26]",
            "financial_fields": {
                "department": "School Education",
                "budget_estimate_cr": 29500.0,
                "revised_estimate_cr": 28500.0,
                "actual_expenditure_cr": 26100.25,
            }
        }
        filtered = filter_supported_citations(
            "School Education actual expenditure in 2025-26 was 26100.25 crore",
            [citation]
        )
        self.assertEqual(len(filtered), 1)

    def test_sql_citation_rejects_mismatched_numeric_value(self):
        """Verify a mismatched numerical claim does not retain a SQL citation."""
        citation = {
            "title": "SpeechEnglish",
            "financial_year": "2025-26",
            "page_number": "SQL Data",
            "citation_label": "[Source: School Education Financial Record, 2025-26]",
            "financial_fields": {
                "department": "School Education",
                "budget_estimate_cr": 29500.0,
                "revised_estimate_cr": 28500.0,
                "actual_expenditure_cr": 26100.25,
            }
        }
        filtered = filter_supported_citations(
            "School Education actual expenditure in 2025-26 was 99999 crore",
            [citation]
        )
        self.assertEqual(filtered, [])

    def test_passage_citation_accepts_paraphrased_source_label(self):
        """Verify paraphrased source titles remain boundedly supported."""
        citation = {
            "title": "AP Budget in Brief 2026-27",
            "document": "AP Budget in Brief 2026-27",
            "financial_year": "2026-27",
            "page_number": 42,
            "citation_label": "[Source: AP Budget in Brief 2026-27, 2026-27, Page 42]"
        }
        filtered = filter_supported_citations(
            "The Budget in Brief states the allocation.",
            [citation]
        )
        self.assertEqual(len(filtered), 1)

    def test_sql_citation_rejects_missing_label_and_value(self):
        citation = {
            "title": "SpeechEnglish",
            "financial_year": "2025-26",
            "page_number": "SQL Data",
            "citation_label": "[Source: School Education Financial Record, 2025-26]",
            "financial_fields": {
                "department": "School Education",
                "budget_estimate_cr": 29500.0,
                "revised_estimate_cr": 28500.0,
                "actual_expenditure_cr": 26100.25,
            }
        }
        self.assertEqual(filter_supported_citations(
            "School Education had a budget in 2025-26.",
            [citation]
        ), [])

    @patch("app.core.llm_engine.call_gemini_api")
    def test_actual_expenditure_preserved_in_sql_citation(self, mock_call_gemini):
        bundle = EvidenceBundle(
            query="What was actual expenditure for School Education?",
            query_type="sql",
            routing_metadata={"primary_year": "2025-26"},
            sql_records=[{
                "financial_year": "2025-26",
                "department": "School Education",
                "scheme_name": "General Departmental Allocation",
                "source_document_title": "SpeechEnglish",
                "budget_estimate_cr": 29500.0,
                "revised_estimate_cr": 28500.0,
                "actual_expenditure_cr": 26100.25,
            }]
        )
        mock_call_gemini.return_value = (
            "School Education actual expenditure in 2025-26 was 26100.25 crore "
            "[Source: School Education Financial Record, 2025-26]"
        )
        result = generate_answer(bundle.query, bundle)
        self.assertEqual(len(result["citations"]), 1)
        excerpt = result["citations"][0]["excerpt"]
        self.assertIn("29500.0", excerpt)
        self.assertIn("28500.0", excerpt)
        self.assertIn("26100.25", excerpt)

    def test_out_of_scope_evidence_bundle_abstains_with_no_citations(self):
        """Verify out-of-domain questions return an explicit abstention and no evidence citations."""
        bundle = EvidenceBundle(
            query="What was the Indian Navy aircraft carrier capital outlay?",
            query_type="sql",
            routing_metadata={"domain_status": "out_of_scope"},
            passages=[],
            sql_records=[],
            sql_aggregations=None
        )
        result = generate_answer(bundle.query, bundle)
        self.assertEqual(result["model_used"], "domain_abstention")
        self.assertEqual(result["citations"], [])
        self.assertIn("union government defense", result["answer"].lower())

    def test_out_of_scope_direct_call_rejects_unrelated_prebuilt_evidence(self):
        """Verify direct generation cannot synthesize from unrelated state evidence."""
        bundle = EvidenceBundle(
            query="Indian Navy aircraft carrier outlay",
            query_type="hybrid",
            routing_metadata={"primary_year": "2026-27"},
            passages=[RetrievedPassage(
                rank=1,
                content="Industries department allocation text.",
                title="Industries & Commerce",
                category="budget_volumes",
                financial_year="2026-27",
                page_number=78,
                weaviate_id="uuid-1",
                document_id=1,
                rerank_score=0.7,
                retrieval_method="hybrid"
            )]
        )
        result = generate_answer(bundle.query, bundle)
        self.assertEqual(result["model_used"], "domain_abstention")
        self.assertEqual(result["citations"], [])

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
