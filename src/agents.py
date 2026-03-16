"""LangGraph agent nodes for news summarization."""

import logging
from typing import TypedDict
from src.utils import clean_text, truncate_text

logger = logging.getLogger(__name__)


class NewsAgentState(TypedDict):
    """Shared state across all agent nodes."""

    article_title: str
    article_description: str
    article_url: str
    article_source: str
    relevance_filter_passed: bool
    summary: str
    user_interests: list[str]
    final_score: float


def relevance_filter_node(state: NewsAgentState) -> NewsAgentState:
    """
    Agent 1: Filter irrelevant articles.

    Checks if article is newsworthy (not spam/promotional).
    """
    title = state["article_title"].lower()
    desc = state["article_description"].lower()
    combined = f"{title} {desc}"

    # Simple heuristic: reject if too short or contains spam keywords
    spam_keywords = ["advertisement", "sponsored", "promoted", "click here"]
    is_spam = any(kw in combined for kw in spam_keywords)
    is_too_short = len(desc) < 50

    passed = not (is_spam or is_too_short)
    state["relevance_filter_passed"] = passed

    logger.info(f"Relevance filter: {state['article_title'][:50]}... → {passed}")
    return state


def summarizer_node(state: NewsAgentState, llm_chain) -> NewsAgentState:
    """
    Agent 2: Generate concise summary using LLM.

    Creates a TL;DR from article title and description.
    """
    if not state["relevance_filter_passed"]:
        state["summary"] = "Article filtered out as irrelevant."
        return state

    try:
        prompt = f"""
You are a news summarizer. Create a concise 2-3 sentence summary.

Title: {state['article_title']}
Content: {state['article_description'][:300]}

Summary:
"""
        summary = llm_chain(prompt)
        state["summary"] = clean_text(summary)[:200]
        logger.info(f"Summary generated for: {state['article_title'][:50]}...")

    except Exception as e:
        logger.error(f"Error in summarizer: {e}")
        state["summary"] = state["article_description"][:100]

    return state


def personalizer_node(state: NewsAgentState) -> NewsAgentState:
    """
    Agent 3: Score relevance to user interests.

    Matches article against user's interest profile.
    """
    user_interests = state.get("user_interests", ["general"])
    combined_text = f"{state['article_title']} {state['article_description']}".lower()

    # Simple keyword matching
    matches = sum(1 for interest in user_interests if interest.lower() in combined_text)
    matched_count = len([i for i in user_interests if i.lower() in combined_text])
    
    relevance_score = (
        min(matched_count / len(user_interests), 1.0) if user_interests else 0.5
    )

    # Boost score if article passed relevance filter
    if state["relevance_filter_passed"]:
        relevance_score = min(relevance_score + 0.2, 1.0)

    state["final_score"] = round(relevance_score, 2)
    logger.info(f"Personalization score: {state['final_score']} for {state['article_title'][:50]}...")
    return state


def create_agent_nodes(llm_chain):
    """Factory to create agent nodes with LLM."""
    def summarizer_with_llm(state: NewsAgentState) -> NewsAgentState:
        return summarizer_node(state, llm_chain)

    return {
        "relevance_filter": relevance_filter_node,
        "summarizer": summarizer_with_llm,
        "personalizer": personalizer_node,
    }
