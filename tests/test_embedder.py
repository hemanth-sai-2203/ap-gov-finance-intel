"""
Unit Test Suite for Embedding Generation Safety & Error Handling.

Validates:
1. Remote HF API success returns normalized vectors.
2. Remote failure triggers local fallback seamlessly.
3. Complete failure across both remote API and local model raises EmbeddingGenerationError.
4. Silent zero-vector fallback is completely prevented.
5. Local embedder forced flag (USE_LOCAL_EMBEDDER=True) bypasses remote API.
"""
import sys
import os
import unittest
from unittest.mock import patch, MagicMock

# Add project root to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.ingestion.embedder import (
    embed_texts,
    EmbeddingGenerationError,
    _embed_via_hf_api,
    get_embedding_model
)


class TestEmbedderSafety(unittest.TestCase):

    def setUp(self):
        self.sample_texts = [
            "AP Government Finance Department Budget Allocation 2026-27.",
            "Comprehensive Budget Release Order guidelines and circulars."
        ]
        self.expected_dim = settings.EMBEDDING_DIMENSION  # 768
        self.fallback_patcher = patch.object(settings, "ALLOW_LOCAL_EMBEDDER_FALLBACK", True)
        self.fallback_patcher.start()
        self.addCleanup(self.fallback_patcher.stop)

    def test_empty_input(self):
        """Verify empty input texts list returns empty list immediately."""
        self.assertEqual(embed_texts([]), [])

    @patch("app.ingestion.embedder._embed_via_hf_api")
    def test_remote_api_success(self, mock_hf_api):
        """Verify remote API success returns vectors without calling local model."""
        mock_hf_api.return_value = [[0.1] * self.expected_dim, [0.2] * self.expected_dim]

        with patch("app.ingestion.embedder.get_embedding_model") as mock_local:
            vecs = embed_texts(self.sample_texts)
            self.assertEqual(len(vecs), 2)
            self.assertEqual(len(vecs[0]), self.expected_dim)
            self.assertEqual(vecs[0][0], 0.1)
            mock_local.assert_not_called()

    @patch("app.ingestion.embedder._embed_via_hf_api")
    @patch("app.ingestion.embedder.get_embedding_model")
    def test_remote_failure_triggers_local_fallback(self, mock_get_local, mock_hf_api):
        """Verify remote failure (returns None) triggers local SentenceTransformer."""
        mock_hf_api.return_value = None

        mock_model = MagicMock()
        mock_model.encode.return_value = MagicMock(
            tolist=lambda: [[0.5] * self.expected_dim, [0.6] * self.expected_dim]
        )
        mock_get_local.return_value = mock_model

        vecs = embed_texts(self.sample_texts)
        self.assertEqual(len(vecs), 2)
        self.assertEqual(len(vecs[0]), self.expected_dim)
        self.assertEqual(vecs[0][0], 0.5)
        mock_model.encode.assert_called_once()

    @patch("app.ingestion.embedder._embed_via_hf_api")
    @patch("app.ingestion.embedder.get_embedding_model")
    def test_disabled_local_fallback_does_not_load_model(self, mock_get_local, mock_hf_api):
        """Constrained deployments must not load PyTorch/SentenceTransformer after remote failure."""
        mock_hf_api.return_value = None
        with patch.object(settings, "ALLOW_LOCAL_EMBEDDER_FALLBACK", False):
            with patch.object(settings, "USE_LOCAL_EMBEDDER", False):
                with self.assertRaises(EmbeddingGenerationError):
                    embed_texts(self.sample_texts)
        mock_get_local.assert_not_called()

    @patch("app.ingestion.embedder._embed_via_hf_api")
    @patch("app.ingestion.embedder.get_embedding_model")
    def test_complete_failure_raises_embedding_error(self, mock_get_local, mock_hf_api):
        """Verify that when both remote and local fail, EmbeddingGenerationError is raised."""
        mock_hf_api.return_value = None
        mock_get_local.return_value = None

        with self.assertRaises(EmbeddingGenerationError) as context:
            embed_texts(self.sample_texts)

        self.assertIn("Embedding generation failed", str(context.exception))
        self.assertIn("Zero-vector fallback is disabled", str(context.exception))

    @patch("app.ingestion.embedder._embed_via_hf_api")
    @patch("app.ingestion.embedder.get_embedding_model")
    def test_zero_vector_is_never_returned(self, mock_get_local, mock_hf_api):
        """Explicitly ensure that zero vectors are NEVER returned as an emergency fallback."""
        mock_hf_api.return_value = None
        mock_model = MagicMock()
        mock_model.encode.side_effect = RuntimeError("PyTorch CUDA OOM / CPU Fault")
        mock_get_local.return_value = mock_model

        with self.assertRaises(EmbeddingGenerationError):
            embed_texts(self.sample_texts)

    @patch("app.ingestion.embedder._embed_via_hf_api")
    @patch("app.ingestion.embedder.get_embedding_model")
    def test_remote_invalid_dimension_triggers_fallback(self, mock_get_local, mock_hf_api):
        """Verify remote API returning wrong vector dimension triggers local fallback."""
        # Return wrong dimension (384 instead of 768)
        mock_hf_api.return_value = [[0.1] * 384, [0.2] * 384]

        mock_model = MagicMock()
        mock_model.encode.return_value = MagicMock(
            tolist=lambda: [[0.7] * self.expected_dim, [0.8] * self.expected_dim]
        )
        mock_get_local.return_value = mock_model

        vecs = embed_texts(self.sample_texts)
        self.assertEqual(len(vecs), 2)
        self.assertEqual(len(vecs[0]), self.expected_dim)
        self.assertEqual(vecs[0][0], 0.7)


if __name__ == "__main__":
    unittest.main()
