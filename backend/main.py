"""FastAPI backend for news summarization."""

import logging
import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.config import REDIS_URL
from src.ingestor import NewsIngestor
from src.graph import NewsAgentGraph
from src.llm import get_ollama_instance

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="News Summarization Agent",
    description="AI-powered news summarization with LangGraph agents",
    version="0.1.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
redis_client = None
ollama_instance = None
agent_graph = None
news_ingestor = None


@app.on_event("startup")
async def startup():
    """Initialize services on startup."""
    global redis_client, ollama_instance, agent_graph, news_ingestor

    logger.info("Starting up services...")

    # Connect to Redis
    try:
        from redis import Redis
        redis_client = Redis.from_url(REDIS_URL, decode_responses=True)
        redis_client.ping()
        logger.info("Connected to Redis")
    except Exception as e:
        logger.error(f"Redis connection failed: {e}")
        redis_client = None

    # Initialize Ollama
    try:
        ollama_instance = get_ollama_instance()
        if not ollama_instance.health_check():
            logger.warning("Ollama health check failed - LLM may not be available")
        else:
            logger.info("Ollama ready")
    except Exception as e:
        logger.error(f"Ollama initialization failed: {e}")
        ollama_instance = None

    # Initialize agent graph
    try:
        if ollama_instance:
            agent_graph = NewsAgentGraph(
                llm_chain=ollama_instance.generate,
                embedding_fn=ollama_instance.embed,
            )
            logger.info("Agent graph initialized")
    except Exception as e:
        logger.error(f"Agent graph initialization failed: {e}")
        agent_graph = None

    # Initialize news ingestor
    try:
        news_ingestor = NewsIngestor()
        logger.info("News ingestor initialized")
    except Exception as e:
        logger.error(f"News ingestor initialization failed: {e}")
        news_ingestor = None


# ============= Request/Response Models =============

class ArticleBase(BaseModel):
    """Base article model."""
    title: str
    description: str
    url: str
    source: str = "manual"


class SummarizeRequest(BaseModel):
    """Request to summarize a single article."""
    article: ArticleBase
    user_interests: list[str] = ["general"]


class UserPreferences(BaseModel):
    """User interests/preferences."""
    user_id: str
    interests: list[str]


class SummaryResponse(BaseModel):
    """Summarized article response."""
    title: str
    summary: str
    source: str
    url: str
    relevance_score: float
    from_cache: bool = False


# ============= Health & System =============

@app.get("/health")
async def health_check():
    """System health check."""
    return {
        "status": "healthy",
        "services": {
            "ollama": ollama_instance is not None and ollama_instance.health_check(),
            "redis": redis_client is not None,
            "agent_graph": agent_graph is not None,
        },
    }


# ============= News Operations =============

@app.get("/news")
async def get_latest_news(source: str = None, limit: int = 10):
    """Fetch and summarize latest news."""
    if not news_ingestor or not agent_graph:
        raise HTTPException(status_code=503, detail="Services not initialized")

    try:
        # Fetch articles
        articles = news_ingestor.fetch_all_feeds()
        articles = news_ingestor.deduplicate_articles(articles)

        # Optionally filter by source
        if source:
            articles = [a for a in articles if a["source"].lower() == source.lower()]

        # Process through agents
        results = agent_graph.process_articles_batch(
            articles[:limit],
            user_interests=["general"],
        )

        return {"articles": results, "count": len(results)}

    except Exception as e:
        logger.error(f"Error fetching news: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/summarize")
async def summarize_article(request: SummarizeRequest):
    """Summarize a single article."""
    if not agent_graph:
        raise HTTPException(status_code=503, detail="Agent graph not initialized")

    try:
        result = agent_graph.process_article(
            title=request.article.title,
            description=request.article.description,
            url=request.article.url,
            source=request.article.source,
            user_interests=request.user_interests,
        )

        return SummaryResponse(**result)

    except Exception as e:
        logger.error(f"Error summarizing article: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============= User Management =============

@app.post("/user/interests")
async def set_user_preferences(preferences: UserPreferences):
    """Store user interests in Redis."""
    if not redis_client:
        raise HTTPException(status_code=503, detail="Redis not available")

    try:
        import json
        redis_client.set(
            f"user:{preferences.user_id}:interests",
            json.dumps(preferences.interests),
            ex=7 * 24 * 3600,  # 1 week TTL
        )
        return {
            "user_id": preferences.user_id,
            "interests": preferences.interests,
            "saved": True,
        }

    except Exception as e:
        logger.error(f"Error saving preferences: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/user/{user_id}/interests")
async def get_user_preferences(user_id: str):
    """Retrieve user interests from Redis."""
    if not redis_client:
        raise HTTPException(status_code=503, detail="Redis not available")

    try:
        import json
        interests_json = redis_client.get(f"user:{user_id}:interests")
        if not interests_json:
            return {"user_id": user_id, "interests": ["general"]}

        interests = json.loads(interests_json)
        return {"user_id": user_id, "interests": interests}

    except Exception as e:
        logger.error(f"Error retrieving preferences: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============= Cache Management =============

@app.get("/cache/stats")
async def cache_statistics():
    """Get semantic cache statistics."""
    if not agent_graph:
        raise HTTPException(status_code=503, detail="Agent graph not initialized")

    return agent_graph.get_cache_stats()


@app.delete("/cache/clear")
async def clear_cache():
    """Clear semantic cache (admin only)."""
    if not agent_graph:
        raise HTTPException(status_code=503, detail="Agent graph not initialized")

    try:
        # Would implement actual cache clearing here
        return {"message": "Cache clear would be implemented", "cleared": False}

    except Exception as e:
        logger.error(f"Error clearing cache: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============= Root =============

@app.get("/")
async def root():
    """API root with documentation link."""
    return {
        "name": "News Summarization Agent",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
    }
