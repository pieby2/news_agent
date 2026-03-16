# Architecture & Design

## System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    User Interfaces                          │
├─────────────────────────────────────────────────────────────┤
│  Streamlit Frontend (8501)   │   FastAPI Swagger (8000)    │
└──────────────┬────────────────────────────────┬─────────────┘
               │                                │
               └────────────────┬───────────────┘
                          ┌─────▼──────┐
                          │ FastAPI    │
                          │ Backend    │
                          └─────┬──────┘
                    ┌──────────┬┴────┬──────────┐
                    │          │     │          │
            ┌───────▼─┐  ┌─────▼──┐ │  ┌──────▼──────┐
            │ RSS     │  │ LangGraph  │  │ Semantic   │
            │Ingestor │  │ Agents     │  │Cache       │
            └─────────┘  └─────┬──┘   │  │(Qdrant)    │
                          │            └──────────────┘
                    ┌─────▼──────────┐
                    │ Ollama LLM     │
                    │ + Embeddings   │
                    └────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                    Data Layer                               │
├─────────────────────────────────────────────────────────────┤
│ Redis (6379)  │  Qdrant (6333)  │  Ollama (11434)          │
└─────────────────────────────────────────────────────────────┘
```

## Component Architecture

### 1. RSS News Ingestor (`src/ingestor.py`)

**Purpose:** Fetch and parse news from multiple RSS feeds

**Feeds Included:**
- TechCrunch
- Reuters
- BBC News
- CNN
- Hacker News

**Process:**
1. Fetch each feed URL using `feedparser`
2. Extract title, description, URL, publish date
3. Clean HTML tags and extra whitespace
4. Deduplicate by GUID/URL

**Output:**
```python
{
    "title": "...",
    "description": "...",
    "url": "...",
    "source": "techcrunch",
    "domain": "techcrunch.com",
    "published": "2026-03-17T..."
}
```

### 2. LangGraph Agent Pipeline (`src/agents.py` + `src/graph.py`)

**Design Pattern:** Sequential multi-agent system with shared state

**3 Agents in Order:**

#### Agent 1: Relevance Filter
- **Input:** Article title + description
- **Logic:** Check for spam keywords, minimum length
- **Output:** Boolean flag (passed/filtered)
- **Latency:** <10ms (local heuristics only)

#### Agent 2: Summarizer
- **Input:** Article content (first 300 chars)
- **Process:** Call Ollama LLM with prompt
- **Prompt Template:**
  ```
  "You are a news summarizer. Create a concise 2-3 sentence summary.
   Title: {title}
   Content: {content}
   Summary:"
  ```
- **Output:** 2-3 sentence TL;DR (~150 tokens max)
- **Latency:** 2-5 seconds (LLM inference)

#### Agent 3: Personalizer
- **Input:** Article + user interests
- **Logic:** Keyword matching against interests
- **Scoring:** (matched_count / total_interests) clamped 0-1
- **Boost:** +0.2 if relevance filter passed
- **Output:** Relevance score 0.0-1.0
- **Latency:** <10ms (text search only)

**State Flow:**
```
Article Input
  ↓ [Agent 1]
Filter Decision (passed: bool)
  ↓ [Agent 2]
Summary (str)
  ↓ [Agent 3]
Final Score (0.0-1.0)
  ↓
Output
```

### 3. Semantic Cache (`src/cache.py`)

**Technology:** Qdrant vector database

**Process:**

#### Saving:
1. Generate embedding: `"Article: {title} Summary: {summary}"`
2. Use Ollama `nomic-embed-text` → 768-dim vector
3. Store point in Qdrant with metadata:
   ```json
   {
     "vector": [0.11, 0.22, ...],  // 768 dims
     "payload": {
       "url": "...",
       "title": "...",
       "summary": "...",
       "source": "techcrunch",
       "created_at": "2026-03-17T...",
       "expires_at": "2026-03-18T..."  // TTL: 24h
     }
   }
   ```

#### Retrieving:
1. Generate query embedding: `"{title}"`
2. Search Qdrant by cosine similarity
3. Check threshold: similarity > 0.95 (very strict)
4. Verify TTL: not expired
5. Return cached summary if all checks pass

**Benefits:**
- Identical articles = same embedding = cache hit
- Similar articles = high similarity score = reuse summary
- 24-hour TTL prevents stale summaries
- O(1) lookup after indexing

### 4. LLM Integration (`src/llm.py`)

**Implementation:** Ollama HTTP API client

**Models:**
- **LLM:** `llama2` (7B parameters) for text generation
- **Embeddings:** `nomic-embed-text` (768 dimensions)

**API Calls:**

Generate Text:
```bash
POST http://localhost:11434/api/generate
{
  "model": "llama2",
  "prompt": "...",
  "temperature": 0.3,  // Low = focused output
  "top_p": 0.9,
  "stream": false
}
```

Generate Embeddings:
```bash
POST http://localhost:11434/api/embeddings
{
  "model": "nomic-embed-text",
  "prompt": "..."
}
→ {"embedding": [0.11, 0.22, ...]}  // 768-dim vector
```

**Latency:**
- Generation: 2-5 seconds per article
- Embedding: <500ms per article

### 5. FastAPI Backend (`backend/main.py`)

**Routes:**

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/health` | System status check |
| `GET` | `/news` | Fetch & summarize latest news |
| `POST` | `/summarize` | Summarize single article |
| `POST` | `/user/interests` | Store user interests |
| `GET` | `/user/{user_id}/interests` | Retrieve interests |
| `GET` | `/cache/stats` | Cache statistics |

**Request Flow Example - `/news`:**

```python
GET /news?source=techcrunch&limit=5
  ↓
1. news_ingestor.fetch_all_feeds()
   → fetch from 5 RSS feeds
   → parse & deduplicate
   → 50+ articles

2. Filter by source (techcrunch only)
   → ~10 articles

3. Limit to 5 articles

4. agent_graph.process_articles_batch(articles)
   ├─ For each article:
   │  ├─ Check cache (hit rate ~30%)
   │  └─ If miss: run 3 agents (30 seconds total)
   └─ Sort by score (descending)

5. Return [sorted articles]
   ↓ ~40 seconds (worst case)
```

### 6. Streamlit Frontend (`frontend/app.py`)

**3 Tabs:**

#### Tab 1: Latest News
- Real-time news feed from RSS (auto-refresh)
- Filter by source
- Adjustable article count
- Shows score + cache status

#### Tab 2: Custom Article
- Paste article title + content
- Rich summary generation
- Personalized relevance score

#### Tab 3: Analytics
- System health (Ollama, Redis, Graph)
- Cache statistics (hit rate, size)
- Configuration info

**State Management:**
- User ID stored in URL (shareable)
- Interests persisted in Redis (7-day TTL)
- API endpoint configurable (localhost vs production)

## Data Structures

### Article Object
```python
{
    "title": str,
    "description": str,  # First 500 chars
    "url": str,
    "source": str,  # "techcrunch", "reuters", etc
    "domain": str,  # Extracted from URL
    "published": str,  # ISO format datetime
    "guid": str  # Unique identifier for dedup
}
```

### Summarized Article Object
```python
{
    "title": str,
    "summary": str,  # 2-3 sentences, ~150 tokens
    "source": str,
    "url": str,
    "relevance_score": float,  # 0.0 to 1.0
    "from_cache": bool,  # Was this cached?
}
```

### User Interests (Redis)
```python
# Key: "user:{user_id}:interests"
# Value: JSON["technology", "business", "science"]
# TTL: 7 days
```

## Performance Characteristics

| Operation | Latency | Throughput | Notes |
|-----------|---------|-----------|-------|
| RSS fetch (5 feeds) | 5-10s | 50 articles | Network dependent |
| Cache hit (Qdrant) | <50ms | 100 req/s | Embedding + search |
| LLM summarization | 2-5s | 1 req/s | Per article |
| Full pipeline (miss) | 10-20s | 1 req/s | All 3 agents |
| User interests lookup | <5ms | 1000 req/s | Redis hash |

## Scaling Considerations

1. **Bottleneck:** Ollama LLM (1 GPU, sequential)
   - **Solution:** Queue system + multiple Ollama replicas

2. **Memory:** Qdrant embeddings (1M articles × 768 dims × 4 bytes = ~3GB)
   - **Solution:** Implement archival (move old to S3)

3. **Network:** RSS fetch (5 feeds × 10 articles = 50 HTTP requests)
   - **Solution:** Cache RSS responses in Redis

4. **Concurrency:** FastAPI can handle but Ollama will queue
   - **Solution:** Async processing queue (Celery + Redis)

## Security Notes

✅ **Implemented:**
- Input validation (Pydantic)
- CORS enabled for frontend
- No hardcoded secrets (uses .env)
- Rate limiting ready (Redis backend prepared)

⚠️ **Not Implemented:**
- Authentication (any user can set interests)
- Authorization (no admin endpoints)
- Input sanitization (HTML in articles)
- TLS/HTTPS (local dev only)

*In production, add:*
- JWT authentication
- API key rate limiting
- Content Security Policy
- Input sanitization
- HTTPS enforcement
