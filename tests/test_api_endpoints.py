"""
FastAPI REST Endpoints Verification Suite with In-Memory SQLite Mock Fixture.
"""
import sys
import os
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Add project root directory to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import Base, get_db
from app.db.models import DocumentModel, DocumentChunkModel, FinancialRecordModel
from app.main import app

# In-memory SQLite for reliable, isolated, offline unit testing
TEST_DATABASE_URL = "sqlite:///:memory:"
test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


class TestFastAPIEndpoints(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(bind=test_engine)
        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

        # Seed test records
        db = TestingSessionLocal()
        doc = DocumentModel(
            title="AP Budget in Brief 2026-27",
            category="budget_volumes",
            financial_year="2026-27",
            language="english",
            source_url="https://finance.ap.gov.in/test.pdf",
            total_pages=50,
            total_chunks=120,
            status="processed"
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)

        record = FinancialRecordModel(
            financial_year="2026-27",
            department="School Education",
            scheme_name="General Education",
            head_of_account="2202",
            budget_estimate_cr=32000.50,
            revised_estimate_cr=28500.00,
            actual_expenditure_cr=26100.25,
            source_document_id=doc.id
        )
        db.add(record)
        db.commit()
        db.close()

    @classmethod
    def tearDownClass(cls):
        Base.metadata.drop_all(bind=test_engine)
        app.dependency_overrides.clear()

    def test_ui_root_endpoint(self):
        """Verify GET / returns the Portal UI HTML."""
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/html", r.headers.get("content-type", ""))
        html = r.text
        self.assertNotIn("590 official government publications", html)
        self.assertNotIn("367 Documents · All Departments", html)
        self.assertNotIn("100% Evidence Grounded", html)
        self.assertIn("Live official publications", html)

    def test_ui_retries_transient_service_errors(self):
        """Verify the browser UI retries cold-start and upstream 502/503/504 failures."""
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        html = r.text
        self.assertIn("fetchQueryWithWakeRetry", html)
        self.assertIn("502, 503, 504", html)
        self.assertIn("Waking services, retrying inquiry", html)

    def test_ui_alias_endpoint(self):
        """Verify GET /ui returns the Portal UI HTML."""
        r = self.client.get("/ui")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/html", r.headers.get("content-type", ""))

    @patch("app.main.postgres_health_check")
    @patch("app.core.weaviate_client.get_weaviate_client")
    def test_health_endpoint(self, mock_get_weaviate, mock_pg_check):
        """Verify GET /health returns system status without external network dependencies."""
        mock_pg_check.return_value = {
            "postgres_status": "ok",
            "document_count": 1,
            "chunk_count": 120
        }
        mock_wv = MagicMock()
        mock_coll = MagicMock()
        mock_coll.aggregate.over_all.return_value = MagicMock(total_count=120)
        mock_wv.collections.get.return_value = mock_coll
        mock_get_weaviate.return_value = mock_wv

        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data.get("status"), "healthy")
        self.assertIn("database", data)
        self.assertEqual(data["database"]["total_documents"], 1)
        self.assertEqual(data["vector_store"]["weaviate_cloud"], "connected")
        self.assertEqual(data["vector_store"]["total_vectors"], 120)

    @patch("app.main.run_query")
    def test_query_endpoint_offline(self, mock_run_query):
        """Verify POST /api/query runs end-to-end question answering pipeline with mock."""
        mock_run_query.return_value = {
            "answer": "The School Education budget for 2026-27 is ₹32,000.50 Crore.",
            "query_type": "sql",
            "citations": [
                {
                    "citation_label": "[Source: AP Budget in Brief 2026-27, 2026-27, Page 12]",
                    "document": "AP Budget in Brief 2026-27",
                    "financial_year": "2026-27",
                    "page": 12
                }
            ],
            "model_used": "deterministic-sql-briefing",
            "retrieved_passages_count": 1
        }
        payload = {"query": "What is the education budget in 2026-27?", "financial_year": "2026-27"}
        r = self.client.post("/api/query", json=payload)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn("answer", data)
        self.assertEqual(data["query_type"], "sql")
        self.assertEqual(len(data["citations"]), 1)

    @patch("app.main.hybrid_search")
    def test_search_endpoint_offline(self, mock_hybrid):
        """Verify POST /api/search returns hybrid search passages with mock."""
        mock_hybrid.return_value = [
            {
                "rank": 1,
                "title": "AP Budget Speech 2026-27",
                "content": "Key priorities include agriculture and irrigation infrastructure.",
                "financial_year": "2026-27",
                "page_number": 5,
                "score": 0.88
            }
        ]
        payload = {"query": "agriculture priorities", "top_k": 5}
        r = self.client.post("/api/search", json=payload)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn("results", data)
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["title"], "AP Budget Speech 2026-27")

    def test_stats_endpoint(self):
        """Verify GET /api/stats returns document count distribution."""
        r = self.client.get("/api/stats")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["total_documents"], 1)
        self.assertIn("budget_volumes", data["categories_distribution"])

    def test_documents_list_endpoint(self):
        """Verify GET /api/documents returns documents array."""
        r = self.client.get("/api/documents")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn("documents", data)
        self.assertEqual(len(data["documents"]), 1)
        self.assertEqual(data["documents"][0]["financial_year"], "2026-27")

    def test_budget_total_endpoint(self):
        """Verify GET /api/budget/total returns SQL aggregations."""
        r = self.client.get("/api/budget/total?financial_year=2026-27")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn("financial_year", data)
        self.assertEqual(data["financial_year"], "2026-27")
        self.assertEqual(data["total_budget_estimate_cr"], 32000.50)

    def test_query_request_rejects_overlong_input(self):
        r = self.client.post("/api/query", json={"query": "x" * 4001, "top_k": 5})
        self.assertEqual(r.status_code, 422)

    @patch("app.main.run_query")
    def test_query_error_does_not_disclose_internal_detail(self, mock_run_query):
        mock_run_query.side_effect = RuntimeError("secret internal connection string")
        r = self.client.post("/api/query", json={"query": "Test query"})
        self.assertEqual(r.status_code, 503)
        self.assertNotIn("secret", r.text)
        self.assertEqual(r.json()["detail"], "The intelligence service is temporarily unavailable.")

    def test_admin_diagnostics_is_disabled_without_admin_key(self):
        r = self.client.get("/api/diagnostics")
        self.assertIn(r.status_code, (503, 401))

    def test_cors_rejects_unapproved_origin(self):
        r = self.client.post(
            "/api/query",
            json={"query": "hello"},
            headers={"Origin": "https://untrusted.example"},
        )
        self.assertIsNone(r.headers.get("access-control-allow-origin"))


if __name__ == "__main__":
    unittest.main()
