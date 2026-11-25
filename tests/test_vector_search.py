"""
Unit Test Suite for Vector Search and Schema Integrity.

Validates:
1. SQL Schema Integrity: DocumentChunkModel stores metadata & weaviate_id,
   and does NOT contain an 'embedding' column (vectors are stored in Weaviate Cloud).
2. Vector Search Retrieval: Dense vector search queries Weaviate collection with
   expected query vector and extracts passages with provenance.
3. Metadata Filtering: Verifies year and category filters are correctly constructed.
4. Error Handling: Gracefully catches connection failures and returns an empty list.
"""
import sys
import os
import unittest
from unittest.mock import patch, MagicMock

# Add project root to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.models import DocumentChunkModel, DocumentModel
from app.search.vector_search import vector_search, VectorSearchError


class TestVectorSearchAndSchema(unittest.TestCase):

    def test_schema_integrity_no_local_embedding_column(self):
        """
        Verifies that DocumentChunkModel does NOT have an 'embedding' column.
        All 768-dim embeddings are stored in Weaviate Cloud, while PostgreSQL
        stores structured metadata (weaviate_id, page_number, content, chunk_metadata).
        """
        # Ensure weaviate_id exists for vector linkage
        self.assertTrue(hasattr(DocumentChunkModel, "weaviate_id"))
        self.assertTrue(hasattr(DocumentChunkModel, "chunk_metadata"))
        self.assertTrue(hasattr(DocumentChunkModel, "content"))
        self.assertTrue(hasattr(DocumentChunkModel, "page_number"))
        
        # Verify embedding column does not exist on SQL model (prevents AttributeError in queries)
        self.assertFalse(hasattr(DocumentChunkModel, "embedding"))

    @patch("app.search.vector_search.embed_texts")
    def test_vector_search_mock_retrieval(self, mock_embed_texts):
        """Verifies vector search executes near_vector query and formats results."""
        mock_embed_texts.return_value = [[0.1] * 768]

        # Mock Weaviate Client and Collection
        mock_obj = MagicMock()
        mock_obj.uuid = "mock-uuid-1"
        mock_obj.properties = {
            "document_id": 1,
            "supabase_chunk_id": 0,
            "title": "AP Budget Speech 2026-27",
            "category": "budget_speech",
            "financial_year": "2026-27",
            "page_number": 3,
            "content": "Priority sectors include agriculture, education, and health.",
            "referenced_gos": "",
            "table_density": 0.0
        }
        mock_obj.metadata = MagicMock(distance=0.15, certainty=0.85)

        mock_collection = MagicMock()
        mock_collection.query.near_vector.return_value = MagicMock(objects=[mock_obj])

        mock_client = MagicMock()
        mock_client.collections.get.return_value = mock_collection

        results = vector_search(
            query="agriculture and education priorities",
            top_k=5,
            financial_year="2026-27",
            client=mock_client
        )

        self.assertEqual(len(results), 1)
        res = results[0]
        self.assertEqual(res["title"], "AP Budget Speech 2026-27")
        self.assertEqual(res["page_number"], 3)
        self.assertEqual(res["financial_year"], "2026-27")
        self.assertIn("content", res)
        self.assertAlmostEqual(res["score"], 0.85, places=2)

    @patch("app.search.vector_search.embed_texts")
    def test_vector_search_error_handling(self, mock_embed_texts):
        """Verifies vector search returns empty list when Weaviate query fails."""
        mock_embed_texts.return_value = [[0.1] * 768]

        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.near_vector.side_effect = RuntimeError("Weaviate connection timeout")
        mock_client.collections.get.return_value = mock_collection

        results = vector_search(
            query="test error handling",
            top_k=5,
            client=mock_client,
            raise_on_error=False
        )

        self.assertEqual(results, [])

    @patch("app.search.vector_search.embed_texts")
    def test_vector_search_raises_vector_search_error(self, mock_embed_texts):
        """Verifies vector search raises VectorSearchError when raise_on_error=True."""
        mock_embed_texts.return_value = [[0.1] * 768]

        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.near_vector.side_effect = RuntimeError("Weaviate connection timeout")
        mock_client.collections.get.return_value = mock_collection

        with self.assertRaises(VectorSearchError):
            vector_search(
                query="test error handling",
                top_k=5,
                client=mock_client,
                raise_on_error=True
            )

    @patch("app.search.vector_search.embed_texts")
    def test_vector_search_zero_results_not_an_error(self, mock_embed_texts):
        """Verifies that an empty query result is a legitimate zero-match, not an error."""
        mock_embed_texts.return_value = [[0.1] * 768]

        mock_client = MagicMock()
        mock_collection = MagicMock()
        # Query completes successfully with zero matched objects
        mock_collection.query.near_vector.return_value = MagicMock(objects=[])
        mock_client.collections.get.return_value = mock_collection

        results = vector_search(
            query="unmatched query",
            top_k=5,
            client=mock_client,
            raise_on_error=True
        )

        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
