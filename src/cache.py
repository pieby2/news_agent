"""Semantic cache using Qdrant."""

import json
import logging
from typing import Optional
from datetime import datetime, timedelta
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from src.config import QDRANT_URL, CACHE_TTL_SECONDS, SEMANTIC_SIMILARITY_THRESHOLD
from src.exception import CacheError, EmbeddingError

logger = logging.getLogger(__name__)


class SemanticCache:
    """Qdrant-based semantic cache for article summaries."""

    def __init__(self, embedding_fn):
        """
        Initialize cache.

        Args:
            embedding_fn: Function to generate embeddings (768-dim vectors)
        """
        self.client = QdrantClient(url=QDRANT_URL)
        self.embedding_fn = embedding_fn
        self.collection_name = "article_summaries"
        self._init_collection()

    def _init_collection(self):
        """Initialize or validate Qdrant collection."""
        try:
            collections = self.client.get_collections()
            collection_names = [c.name for c in collections.collections]

            if self.collection_name not in collection_names:
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=768,  # nomic-embed-text dimension
                        distance=Distance.COSINE,
                    ),
                )
                logger.info(f"Created Qdrant collection: {self.collection_name}")
            else:
                logger.info(f"Using existing Qdrant collection: {self.collection_name}")

        except Exception as e:
            logger.error(f"Error initializing Qdrant collection: {e}")
            raise CacheError(f"Failed to init Qdrant: {str(e)}")

    def save_summary(
        self,
        article_url: str,
        title: str,
        summary: str,
        source: str,
    ) -> bool:
        """
        Save article summary to semantic cache.

        Args:
            article_url: Unique article identifier
            title: Article title
            summary: Generated summary
            source: News source

        Returns:
            True if saved successfully
        """
        try:
            # Generate embedding for the article
            query_text = f"Article: {title} Summary: {summary}"
            embedding = self.embedding_fn(query_text)

            # Generate unique point ID (hash of URL)
            point_id = abs(hash(article_url)) % (10**9)

            # Prepare metadata with TTL
            now = datetime.utcnow()
            expires_at = (now + timedelta(seconds=CACHE_TTL_SECONDS)).isoformat()

            payload = {
                "url": article_url,
                "title": title,
                "summary": summary,
                "source": source,
                "created_at": now.isoformat(),
                "expires_at": expires_at,
            }

            # Store in Qdrant
            self.client.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=point_id,
                        vector=embedding,
                        payload=payload,
                    )
                ],
            )

            logger.info(f"Saved summary to cache: {article_url}")
            return True

        except Exception as e:
            logger.error(f"Error saving to cache: {e}")
            return False

    def recall_summary(
        self,
        title: str,
        similarity_threshold: float = SEMANTIC_SIMILARITY_THRESHOLD,
    ) -> Optional[dict]:
        """
        Retrieve cached summary via semantic similarity.

        Args:
            title: Article title to search for
            similarity_threshold: Minimum cosine similarity (0-1)

        Returns:
            Cached summary dict if found and not expired, else None
        """
        try:
            # Generate embedding for the query
            embedding = self.embedding_fn(title)

            # Search in Qdrant
            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=embedding,
                limit=1,
                score_threshold=similarity_threshold,
            )

            if not results:
                return None

            result = results[0]
            payload = result.payload

            # Check TTL
            expires_at = datetime.fromisoformat(payload.get("expires_at", ""))
            if datetime.utcnow() > expires_at:
                logger.info(f"Cache entry expired: {payload.get('url')}")
                return None

            logger.info(f"Cache hit for: {title}")
            return payload

        except Exception as e:
            logger.error(f"Error recalling from cache: {e}")
            return None

    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        try:
            collection_info = self.client.get_collection(self.collection_name)
            return {
                "total_points": collection_info.points_count,
                "collection_name": self.collection_name,
                "vector_size": 768,
            }
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {"error": str(e)}
