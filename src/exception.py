"""Custom exceptions for news summarization agent."""


class NewsAgentException(Exception):
    """Base exception for news agent."""
    pass


class NewsIngestError(NewsAgentException):
    """Error fetching/parsing news."""
    pass


class AgentExecutionError(NewsAgentException):
    """Error during agent execution."""
    pass


class CacheError(NewsAgentException):
    """Error with semantic cache."""
    pass


class EmbeddingError(NewsAgentException):
    """Error generating embeddings."""
    pass
