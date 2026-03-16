import os
from dotenv import load_dotenv

load_dotenv()

# Services
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

# Models
LLM_MODEL = "llama2"  # Pull with: ollama pull llama2
EMBEDDING_MODEL = "nomic-embed-text"  # Pull with: ollama pull nomic-embed-text

# Cache
CACHE_TTL_SECONDS = 86400  # 24 hours
SEMANTIC_SIMILARITY_THRESHOLD = 0.95

# RSS Feeds
RSS_FEEDS = {
    "techcrunch": "https://techcrunch.com/feed/",
    "reuters": "https://www.reuters.com/finance/",
    "bbc": "http://feeds.bbc.co.uk/news/rss.xml",
    "cnn": "http://rss.cnn.com/rss/cnn_topstories.rss",
    "hn": "https://news.ycombinator.com/rss",
}

# Agent config
MAX_SUMMARY_LENGTH = 150  # tokens
USER_INTERESTS_DEFAULT = ["technology", "business", "science"]

# API
API_HOST = "0.0.0.0"
API_PORT = 8000

# Streamlit
STREAMLIT_PORT = 8501
