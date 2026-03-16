"""Ollama LLM integration."""

import logging
import httpx
from src.config import OLLAMA_BASE_URL, LLM_MODEL, EMBEDDING_MODEL
from src.exception import EmbeddingError

logger = logging.getLogger(__name__)


class OllamaLLM:
    """Wrapper for Ollama local LLM."""

    def __init__(self, base_url: str = OLLAMA_BASE_URL):
        self.base_url = base_url
        self.llm_model = LLM_MODEL
        self.embedding_model = EMBEDDING_MODEL

    def generate(self, prompt: str, stream: bool = False) -> str:
        """
        Generate text using Ollama.

        Args:
            prompt: Input prompt
            stream: If True, return generator; if False, wait for full response

        Returns:
            Generated text
        """
        try:
            url = f"{self.base_url}/api/generate"
            payload = {
                "model": self.llm_model,
                "prompt": prompt,
                "stream": False,  # Wait for full response
                "temperature": 0.3,  # Lower temp = more focused
                "top_p": 0.9,
            }

            with httpx.Client(timeout=60.0) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()

                result = response.json()
                text = result.get("response", "").strip()
                logger.debug(f"LLM generated {len(text)} characters")
                return text

        except Exception as e:
            logger.error(f"Error calling Ollama: {e}")
            raise Exception(f"LLM error: {str(e)}")

    def embed(self, text: str) -> list[float]:
        """
        Generate embeddings using Ollama.

        Args:
            text: Text to embed

        Returns:
            768-dimensional embedding vector
        """
        try:
            url = f"{self.base_url}/api/embeddings"
            payload = {
                "model": self.embedding_model,
                "prompt": text,
            }

            with httpx.Client(timeout=30.0) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()

                result = response.json()
                embedding = result.get("embedding", [])

                if not embedding or len(embedding) != 768:
                    raise EmbeddingError(
                        f"Invalid embedding size: {len(embedding)}, expected 768"
                    )

                logger.debug(f"Generated embedding for {len(text)} chars")
                return embedding

        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise EmbeddingError(f"Embedding error: {str(e)}")

    def health_check(self) -> bool:
        """Check if Ollama is running."""
        try:
            url = f"{self.base_url}/api/tags"
            with httpx.Client(timeout=5.0) as client:
                response = client.get(url)
                return response.status_code == 200
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            return False


# Global instance
_ollama = None


def get_ollama_instance() -> OllamaLLM:
    """Get or create global Ollama instance."""
    global _ollama
    if _ollama is None:
        _ollama = OllamaLLM()
    return _ollama
