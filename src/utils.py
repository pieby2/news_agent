"""Utility functions."""

import re
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """Clean HTML tags and extra whitespace."""
    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", text)
    # Remove extra whitespace
    text = re.sub(r"\s+", " ", text)
    # Decode HTML entities
    text = text.replace("&nbsp;", " ")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = text.replace("&amp;", "&")
    return text.strip()


def truncate_text(text: str, max_length: int = 500) -> str:
    """Truncate text to max length."""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."


def get_timestamp() -> str:
    """Get ISO format timestamp."""
    return datetime.utcnow().isoformat()


def extract_domain(url: str) -> str:
    """Extract domain from URL."""
    try:
        from urllib.parse import urlparse
        return urlparse(url).netloc
    except Exception as e:
        logger.error(f"Error parsing URL {url}: {e}")
        return "unknown"


def relevance_score(
    text: str,
    keywords: list[str],
) -> float:
    """Simple keyword-based relevance scoring (0.0 to 1.0)."""
    if not text or not keywords:
        return 0.5
    
    text_lower = text.lower()
    matches = sum(1 for kw in keywords if kw.lower() in text_lower)
    return min(matches / len(keywords), 1.0)


def format_summary(
    title: str,
    summary: str,
    source: str,
    url: str,
    score: float,
) -> dict:
    """Format article summary for API response."""
    return {
        "title": title,
        "summary": summary,
        "source": source,
        "url": url,
        "relevance_score": round(score, 2),
        "timestamp": get_timestamp(),
    }
