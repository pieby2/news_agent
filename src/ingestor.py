"""News ingestion from RSS feeds."""

import logging
import feedparser
from typing import Optional
from datetime import datetime
from src.config import RSS_FEEDS
from src.exception import NewsIngestError
from src.utils import clean_text, extract_domain

logger = logging.getLogger(__name__)


class NewsIngestor:
    """Fetch and parse news from RSS feeds."""

    def __init__(self):
        self.feeds = RSS_FEEDS
        self.articles = []

    def fetch_feed(self, feed_url: str, source_name: str) -> list[dict]:
        """Fetch and parse a single RSS feed."""
        try:
            feed = feedparser.parse(feed_url)
            articles = []

            for entry in feed.entries[:10]:  # Limit to 10 articles per feed
                article = {
                    "title": entry.get("title", ""),
                    "description": clean_text(entry.get("summary", "")),
                    "url": entry.get("link", ""),
                    "source": source_name,
                    "domain": extract_domain(entry.get("link", "")),
                    "published": entry.get("published", datetime.utcnow().isoformat()),
                    "guid": entry.get("id", entry.get("link", "")),
                }

                # Skip if missing critical fields
                if not article["title"] or not article["url"]:
                    continue

                articles.append(article)

            logger.info(f"Fetched {len(articles)} articles from {source_name}")
            return articles

        except Exception as e:
            logger.error(f"Error fetching feed {feed_url}: {e}")
            raise NewsIngestError(f"Failed to fetch {source_name}: {str(e)}")

    def fetch_all_feeds(self) -> list[dict]:
        """Fetch articles from all configured feeds."""
        all_articles = []

        for source_name, feed_url in self.feeds.items():
            try:
                articles = self.fetch_feed(feed_url, source_name)
                all_articles.extend(articles)
            except Exception as e:
                logger.warning(f"Skipping {source_name}: {e}")
                continue

        logger.info(f"Total articles ingested: {len(all_articles)}")
        return all_articles

    def deduplicate_articles(self, articles: list[dict]) -> list[dict]:
        """Remove duplicate articles by URL/GUID."""
        seen = set()
        deduped = []

        for article in articles:
            guid = article.get("guid") or article.get("url")
            if guid not in seen:
                seen.add(guid)
                deduped.append(article)

        logger.info(f"Deduplicated: {len(articles)} → {len(deduped)}")
        return deduped
