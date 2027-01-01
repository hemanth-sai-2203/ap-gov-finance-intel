import os
import logging
from typing import List, Any, Optional
import httpx
from app.core.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DEFAULT_MODEL_NAME = settings.EMBEDDING_MODEL_NAME or "BAAI/bge-base-en-v1.5"

_model_instance = None


class EmbeddingGenerationError(RuntimeError):
    """Raised when embedding generation fails across remote API and local fallback models."""
    pass


def _get_hf_token() -> Optional[str]:
    return settings.HF_TOKEN or settings.HUGGINGFACE_API_KEY or os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_API_KEY")


def _embed_via_hf_api(texts: List[str], model_name: str = DEFAULT_MODEL_NAME) -> Optional[List[List[float]]]:
    """
    Calls Hugging Face Serverless Inference API for fast, zero-RAM embedding generation.
    Returns 768-dim normalized embedding vectors.
    """
    token = _get_hf_token()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    # Standard HF Inference endpoints
    endpoints = [
        f"https://router.huggingface.co/hf-inference/models/{model_name}",
        f"https://api-inference.huggingface.co/pipeline/feature-extraction/{model_name}",
        f"https://api-inference.huggingface.co/models/{model_name}",
    ]

    for url in endpoints:
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(
                    url,
                    headers=headers,
                    json={"inputs": texts if len(texts) > 1 else texts[0], "options": {"wait_for_model": True}}
                )
                if response.status_code == 200:
                    data = response.json()
                    # If single text, HF returns [float, ...], convert to [[float, ...]]
                    if isinstance(data, list) and len(data) > 0:
                        if isinstance(data[0], (int, float)):
                            data = [data]
                        return data
                elif response.status_code in (401, 402, 403):
                    logger.info(f"HF API returned status {response.status_code} ({response.text[:80]}). Immediately falling back to local embedder.")
                    return None
                else:
                    logger.debug(f"HF API endpoint {url} returned {response.status_code}: {response.text[:120]}")
        except Exception as e:
            logger.debug(f"HF API attempt at {url} failed: {e}")

    return None


def get_embedding_model(model_name: str = DEFAULT_MODEL_NAME) -> Any:
    """
    Direct SentenceTransformer singleton with CPU multi-threading.
    Loads lazily on first embedding request to prevent server startup blocking.
    """
    global _model_instance
    if _model_instance is None:
        try:
            import torch
            from sentence_transformers import SentenceTransformer
            num_threads = min(4, os.cpu_count() or 1)
            torch.set_num_threads(num_threads)
            logger.info(f"Loading local embedding model: {model_name} (CPU threads={num_threads})...")
            try:
                _model_instance = SentenceTransformer(model_name, device="cpu", local_files_only=True)
            except Exception:
                _model_instance = SentenceTransformer(model_name, device="cpu")
            logger.info(f"[OK] Local embedding model '{model_name}' loaded successfully.")
        except Exception as e:
            logger.warning(f"Could not load local SentenceTransformer: {e}")
            return None
    return _model_instance


def embed_texts(texts: List[str], model_name: str = DEFAULT_MODEL_NAME) -> List[List[float]]:
    """
    Generates embeddings for texts.
    Prioritizes HuggingFace Serverless API (0 MB local RAM), with graceful local fallback.

    Raises:
        EmbeddingGenerationError: If all embedding backends (remote HF API and local model) fail.
        Never returns a silent zero-vector fallback.
    """
    if not texts:
        return []

    # 1. Try remote API first unless local is explicitly forced
    if not settings.USE_LOCAL_EMBEDDER:
        try:
            api_vectors = _embed_via_hf_api(texts, model_name)
            if api_vectors is not None and len(api_vectors) == len(texts):
                # Validate dimensions: must match configured dimension and not be empty
                if all(isinstance(v, list) and len(v) == settings.EMBEDDING_DIMENSION for v in api_vectors):
                    return api_vectors
                else:
                    logger.warning("Remote HF API returned vectors with invalid dimensions. Attempting local fallback.")
        except Exception as e:
            logger.warning(f"Remote HF API call failed ({e}). Attempting local fallback.")

    # 2. Local fallback is opt-in because loading PyTorch/SentenceTransformer
    # can exceed memory limits on constrained web-service instances.
    allow_local_fallback = settings.USE_LOCAL_EMBEDDER or settings.ALLOW_LOCAL_EMBEDDER_FALLBACK
    if allow_local_fallback:
        model = get_embedding_model(model_name)
        if model is not None:
            try:
                logger.info(f"Generating local embeddings for {len(texts)} chunks...")
                vectors = model.encode(
                    texts,
                    batch_size=128,
                    show_progress_bar=False,
                    normalize_embeddings=True
                )
                vec_list = vectors.tolist()
                if len(vec_list) == len(texts) and all(len(v) == settings.EMBEDDING_DIMENSION for v in vec_list):
                    return vec_list
                logger.warning("Local SentenceTransformer returned vectors with invalid dimensions.")
            except Exception as e:
                logger.error(f"Local SentenceTransformer encoding failed: {e}")

    # 3. Explicit exception — NEVER return silent zero-vectors to prevent vector store corruption
    err_msg = (
        f"Embedding generation failed for {len(texts)} texts using model '{model_name}'. "
        f"Remote HF API and local SentenceTransformer both failed or are unavailable. "
        f"Zero-vector fallback is disabled to prevent database and index corruption."
    )
    logger.error(err_msg)
    raise EmbeddingGenerationError(err_msg)


if __name__ == "__main__":
    test_texts = ["Andhra Pradesh state budget allocations for education and health."]
    vecs = embed_texts(test_texts)
    print(f"Test embedding vector length: {len(vecs[0])}")  # Expected: 768

