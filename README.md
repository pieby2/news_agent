# News Summarization Agent

AI-powered news summarization platform using LangGraph multi-agent system. Fetches news from RSS feeds, intelligently summarizes with semantic caching, and serves personalized content.

## Quick Start

### 1. Install Dependencies
```bash
pip install -e .
```

### 2. Start Services (Docker)
```bash
docker-compose up -d
```

Services:
- **Ollama**: http://localhost:11434 (pull models: `ollama pull nomic-embed-text llama2`)
- **Qdrant**: http://localhost:6333 (vector DB)
- **Redis**: localhost:6379 (cache)

### 3. Run Backend
```bash
cd backend
python main.py
# API: http://localhost:8000/docs
```

### 4. Run Frontend
```bash
streamlit run frontend/app.py
# UI: http://localhost:8501
```

## Features

✅ **Multi-Agent Pipeline**
- Relevance Filter: Does this article matter?
- Summarizer: TL;DR generation
- Personalizer: User interest matching

✅ **Semantic Caching**
- Same article → same summary (24h cache)
- Cosine similarity > 0.95 = cache hit
- Saves LLM inference time

✅ **Real-time RSS Feeds**
- TechCrunch, Reuters, BBC, CNN
- Automatic hourly refresh
- Configurable feed sources

✅ **User Preferences**
- Store interests in Redis
- Rank news by relevance to user profile
- Learn from what users read

## Architecture

```
RSS Feeds (hourly cron)
  ↓
Article Ingestion
  ↓
Agent 1: Relevance Filter (is this news?)
  ↓
Qdrant Semantic Cache Lookup (similarity > 0.95?)
  ├─ HIT: Return cached summary + ranking
  └─ MISS: Agent 2 & 3 run
      ├─ Agent 2: Summarize
      ├─ Agent 3: Personalize (by user interests)
      └─ Save to Qdrant
  ↓
Streamlit UI: Display ranked news per user
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | System status |
| `POST` | `/user/interests` | Set user interests |
| `GET` | `/news` | Get latest summarized news |
| `POST` | `/news/summarize` | Summarize single article |
| `GET` | `/cache/stats` | Qdrant cache hit statistics |

## Configuration

Create `.env`:
```
OLLAMA_BASE_URL=http://localhost:11434
QDRANT_URL=http://localhost:6333
REDIS_URL=redis://localhost:6379
RSS_FEEDS=techcrunch,reuters,bbc,cnn
```

## Development

```bash
# Format
black src backend frontend

# Lint
pylint src backend frontend
```

## Performance Notes

- First article summarization: ~3-5 seconds (LLM inference)
- Cached summaries: ~100ms (Qdrant lookup + Redis rank)
- Memory footprint: ~2GB (Ollama + Qdrant)
- Can process ~100 articles/hour
