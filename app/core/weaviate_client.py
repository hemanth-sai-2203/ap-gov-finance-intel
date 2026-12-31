import os
import time
import logging
import weaviate
from weaviate.classes.init import Auth, AdditionalConfig, Timeout
from app.core.config import settings

logger = logging.getLogger(__name__)

WEAVIATE_URL = settings.WEAVIATE_URL
WEAVIATE_API_KEY = settings.WEAVIATE_API_KEY
WEAVIATE_INDEX_NAME = settings.WEAVIATE_INDEX_NAME or "GovIntelDocument"


_WEAVIATE_LAST_FAILED = 0
_WEAVIATE_COOLDOWN = 10  # seconds to skip Weaviate after failure


def get_weaviate_client(max_retries: int = 2, retry_delay: float = 0.5):
    """
    Returns a connected Weaviate Cloud client with fast failover and circuit breaker protection.
    """
    global _WEAVIATE_LAST_FAILED
    now = time.time()
    if now - _WEAVIATE_LAST_FAILED < _WEAVIATE_COOLDOWN:
        raise ConnectionError("Weaviate Cloud is currently in failover cooldown. Bypassing directly to PostgreSQL.")

    if not WEAVIATE_URL or not WEAVIATE_API_KEY:
        raise ValueError("WEAVIATE_URL and WEAVIATE_API_KEY must be set in .env")

    for attempt in range(1, max_retries + 1):
        try:
            client = weaviate.connect_to_weaviate_cloud(
                cluster_url=WEAVIATE_URL,
                auth_credentials=Auth.api_key(WEAVIATE_API_KEY),
                additional_config=AdditionalConfig(
                    timeout=Timeout(init=20, query=25, insert=25)
                ),
                skip_init_checks=True
            )
            return client
        except Exception as e:
            if attempt == max_retries:
                _WEAVIATE_LAST_FAILED = time.time()
                logger.warning(f"Weaviate connection failed after {max_retries} attempts ({e}). Circuit breaker activated.")
                raise e
            time.sleep(retry_delay)


def get_weaviate_collection_count(client=None) -> int:
    """Return collection count using the v4 collection API and gRPC aggregate support."""
    close_client = False
    if client is None:
        client = get_weaviate_client()
        close_client = True
    try:
        collection = client.collections.get(WEAVIATE_INDEX_NAME)
        aggregate = collection.aggregate.over_all(total_count=True)
        return int(aggregate.total_count or 0)
    finally:
        if close_client:
            client.close()

