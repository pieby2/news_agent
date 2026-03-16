"""LangGraph orchestrator for agent workflow."""

import logging
from typing import Callable
from langgraph.graph import END, StateGraph

from src.agents import NewsAgentState, create_agent_nodes
from src.cache import SemanticCache
from src.utils import format_summary

logger = logging.getLogger(__name__)


class NewsAgentGraph:
    """LangGraph-based news analysis pipeline."""

    def __init__(self, llm_chain: Callable, embedding_fn: Callable):
        """
        Initialize the agent graph.

        Args:
            llm_chain: Function to call LLM (takes prompt, returns response)
            embedding_fn: Function to generate embeddings (takes text, returns 768-dim vector)
        """
        self.llm_chain = llm_chain
        self.embedding_fn = embedding_fn
        self.cache = SemanticCache(embedding_fn)
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow."""
        graph = StateGraph(NewsAgentState)

        # Create agent nodes
        nodes = create_agent_nodes(self.llm_chain)

        # Add nodes to graph
        graph.add_node("relevance_filter", nodes["relevance_filter"])
        graph.add_node("summarizer", nodes["summarizer"])
        graph.add_node("personalizer", nodes["personalizer"])

        # Define edges (sequential: filter → summarizer → personalizer)
        graph.add_edge("relevance_filter", "summarizer")
        graph.add_edge("summarizer", "personalizer")
        graph.add_edge("personalizer", END)

        # Set entry point
        graph.set_entry_point("relevance_filter")

        # Compile
        return graph.compile()

    def process_article(
        self,
        title: str,
        description: str,
        url: str,
        source: str,
        user_interests: list[str] = None,
    ) -> dict:
        """
        Process a single article through the agent pipeline.

        Args:
            title: Article title
            description: Article content/summary
            url: Article URL
            source: News source name
            user_interests: List of user interests for personalization

        Returns:
            Dict with summary, score, and metadata
        """
        if user_interests is None:
            user_interests = ["general"]

        # Check semantic cache first
        cached = self.cache.recall_summary(title)
        if cached:
            return {
                "title": cached.get("title"),
                "summary": cached.get("summary"),
                "source": cached.get("source"),
                "url": cached.get("url"),
                "relevance_score": 0.95,  # High confidence for cached
                "from_cache": True,
            }

        # Initial state
        initial_state = NewsAgentState(
            article_title=title,
            article_description=description,
            article_url=url,
            article_source=source,
            relevance_filter_passed=False,
            summary="",
            user_interests=user_interests,
            final_score=0.0,
        )

        # Run through agent graph
        try:
            final_state = self.graph.invoke(initial_state)
            logger.info(f"Agent pipeline complete for: {title[:50]}...")

            # If article passed relevance filter, cache the summary
            if final_state["relevance_filter_passed"]:
                self.cache.save_summary(
                    article_url=url,
                    title=title,
                    summary=final_state["summary"],
                    source=source,
                )

            return {
                "title": final_state["article_title"],
                "summary": final_state["summary"],
                "source": final_state["article_source"],
                "url": final_state["article_url"],
                "relevance_score": final_state["final_score"],
                "from_cache": False,
            }

        except Exception as e:
            logger.error(f"Error processing article: {e}")
            return {
                "title": title,
                "summary": f"Error processing: {str(e)}",
                "source": source,
                "url": url,
                "relevance_score": 0.0,
                "from_cache": False,
                "error": True,
            }

    def process_articles_batch(
        self,
        articles: list[dict],
        user_interests: list[str] = None,
    ) -> list[dict]:
        """
        Process multiple articles and return sorted by relevance.

        Args:
            articles: List of article dicts with title, description, url, source
            user_interests: User interests for all articles

        Returns:
            List of processed articles sorted by relevance_score (descending)
        """
        results = []

        for article in articles:
            result = self.process_article(
                title=article.get("title", ""),
                description=article.get("description", ""),
                url=article.get("url", ""),
                source=article.get("source", "unknown"),
                user_interests=user_interests,
            )
            results.append(result)

        # Sort by relevance score (descending)
        results.sort(key=lambda x: x["relevance_score"], reverse=True)
        logger.info(f"Processed {len(results)} articles, sorted by relevance")

        return results

    def get_cache_stats(self) -> dict:
        """Get semantic cache statistics."""
        return self.cache.get_cache_stats()
