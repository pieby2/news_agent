# Quick Start Guide

## ⚡ 5-Minute Setup

### Prerequisites
- Docker & Docker Compose
- 10GB free disk space (for Ollama models)

### Step 1: Clone & Navigate
```bash
cd news-summarization-agent
```

### Step 2: Copy Environment (Optional)
```bash
cp .env.example .env
```

### Step 3: Run Setup Script
**On Linux/Mac:**
```bash
chmod +x run.sh
./run.sh
```

**On Windows:**
```bash
docker-compose up -d
```

### Step 4: Download Models (First time only)
```bash
docker exec news-ollama ollama pull llama2
docker exec news-ollama ollama pull nomic-embed-text
```

This takes 3-5 minutes. You'll see download progress.

### Step 5: Open Services
- **UI:** http://localhost:8501
- **API Docs:** http://localhost:8000/docs
- **Qdrant Admin:** http://localhost:6333/dashboard

## 🚀 First Run

### Via Web UI
1. Open http://localhost:8501
2. Click "🔄 Refresh" in "Latest News" tab
3. Wait 30-60 seconds for articles to load
4. Edit interests in sidebar → "💾 Save Interests"

### Via API
```bash
# Get latest news
curl http://localhost:8000/news?limit=3

# Summarize custom article
curl -X POST http://localhost:8000/summarize \
  -H "Content-Type: application/json" \
  -d '{
    "article": {
      "title": "Python 3.12 Released",
      "description": "New version of Python...",
      "url": "https://example.com",
      "source": "dev-news"
    },
    "user_interests": ["python", "programming"]
  }'

# View API documentation
open http://localhost:8000/docs
```

## 📊 Check Status

```bash
# All services running?
docker-compose ps

# View logs
docker-compose logs api
docker-compose logs frontend

# Stop everything
docker-compose down
```

## ⚙️ Configuration

Edit `.env` to customize:

```bash
# Use different models
LLM_MODEL=mistral  # Requires: ollama pull mistral
EMBEDDING_MODEL=all-minilm

# Change cache TTL (seconds)
CACHE_TTL_SECONDS=43200  # 12 hours

# Adjust cache strictness
SEMANTIC_SIMILARITY_THRESHOLD=0.9  # Less strict

# Custom RSS feeds (edit src/config.py)
RSS_FEEDS = {
    "mysite": "https://example.com/feed",
    ...
}
```

## 🔧 Development

### Install locally (if not using Docker)
```bash
pip install -e .

# Run services separately
ollama serve
redis-server
docker run -p 6333:6333 qdrant/qdrant
uvicorn backend.main:app --reload
streamlit run frontend/app.py
```

### Code Structure
```
src/
  ├── agents.py       # LangGraph agent nodes
  ├── cache.py        # Qdrant semantic cache
  ├── config.py       # Configuration
  ├── exception.py    # Custom exceptions
  ├── graph.py        # Agent orchestration
  ├── ingestor.py     # RSS feed fetching
  ├── llm.py          # Ollama integration
  └── utils.py        # Helper functions

backend/
  └── main.py         # FastAPI routes

frontend/
  └── app.py          # Streamlit UI
```

### Running Tests
```bash
pytest
```

## 🐛 Troubleshooting

### "Cannot connect to API"
```bash
# Check if API is running
docker logs news-api

# Restart API
docker-compose restart api
```

### "Ollama not responding"
```bash
# Check Ollama is running
curl http://localhost:11434/api/tags

# Pull required models
docker exec news-ollama ollama pull llama2
docker exec news-ollama ollama pull nomic-embed-text

# Restart Ollama
docker-compose restart ollama
```

### "Qdrant connection error"
```bash
# Check Qdrant is running
curl http://localhost:6333/health

# Restart Qdrant
docker-compose restart qdrant
```

### "Slow article summarization"
This is normal! First-time summaries take 3-5 seconds per article because Ollama is running on your local machine. Cached articles load in <100ms.

To speed up:
- Use a faster LLM: `MISTRAL` (smaller)
- Buy GPU/CUDA support
- Use cloud APIs instead of local Ollama

## 📚 Full Documentation

See [ARCHITECTURE.md](ARCHITECTURE.md) for:
- Component diagrams
- Data flow explanations
- Performance characteristics
- Scaling considerations

## 🎯 Next Steps

1. **Add custom RSS feeds** → Edit `src/config.py`
2. **Change LLM models** → `OLLAMA_BASE_URL`, swap Ollama instances
3. **Persist data** → Add S3 integration to save summaries
4. **Add authentication** → JWT token validation
5. **Deploy to cloud** → Docker → ECR → Kubernetes/ECS

## 💬 Support

- **API Issues:** Check http://localhost:8000/docs
- **UI Issues:** Check browser console (F12)
- **Model Issues:** See Ollama logs: `docker logs news-ollama`
