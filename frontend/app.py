"""Streamlit frontend for news summarization."""

import os
import streamlit as st
import requests
import json
from datetime import datetime


NEWS_TIMEOUT_SECONDS = int(os.getenv("NEWS_TIMEOUT_SECONDS", "180"))
SUMMARIZE_TIMEOUT_SECONDS = int(os.getenv("SUMMARIZE_TIMEOUT_SECONDS", "180"))
DEFAULT_ARTICLE_LIMIT = int(os.getenv("DEFAULT_ARTICLE_LIMIT", "3"))

# Page config
st.set_page_config(
    page_title="News Summarization Agent",
    page_icon="📰",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Sidebar
st.sidebar.title("⚙️ Settings")

# API URL
API_URL = st.sidebar.text_input(
    "API URL",
    value=os.getenv("API_URL", "http://localhost:8000"),
    help="Base URL of the news API",
)

# User ID
user_id = st.sidebar.text_input(
    "User ID",
    value="default_user",
    help="Your unique user identifier",
)

# User interests
st.sidebar.subheader("📌 Your Interests")
interest_input = st.sidebar.text_area(
    "Enter interests (comma-separated)",
    value="technology,business,science",
    height=100,
)
user_interests = [i.strip() for i in interest_input.split(",") if i.strip()]

# Save interests button
if st.sidebar.button("💾 Save Interests", key="save_interests"):
    try:
        response = requests.post(
            f"{API_URL}/user/interests",
            json={"user_id": user_id, "interests": user_interests},
            timeout=5,
        )
        if response.status_code == 200:
            st.sidebar.success("✅ Interests saved!")
        else:
            st.sidebar.error(f"Error: {response.status_code}")
    except Exception as e:
        st.sidebar.error(f"Connection error: {e}")

# Main content
st.title("📰 News Summarization Agent")
st.markdown(
    "AI-powered news summarization with intelligent multi-agent analysis"
)

# Tabs
tab1, tab2, tab3 = st.tabs(["📊 Latest News", "✍️ Custom Article", "📈 Analytics"])

# ============= TAB 1: Latest News =============

with tab1:
    st.subheader("Latest News from RSS Feeds")

    col1, col2, col3 = st.columns([2, 1, 1])

    with col1:
        source_filter = st.selectbox(
            "Filter by source",
            ["all", "techcrunch", "reuters", "bbc", "cnn", "hn"],
            key="source_filter",
        )

    with col2:
        num_articles = st.number_input(
            "Number of articles",
            min_value=1,
            max_value=20,
            value=DEFAULT_ARTICLE_LIMIT,
        )

    with col3:
        refresh_btn = st.button("🔄 Refresh", key="refresh_news")

    if refresh_btn:

        with st.spinner("Fetching and analyzing articles..."):
            try:
                params = {}
                if source_filter != "all":
                    params["source"] = source_filter
                params["limit"] = num_articles

                response = requests.get(
                    f"{API_URL}/news",
                    params=params,
                    timeout=(10, NEWS_TIMEOUT_SECONDS),
                )
                response.raise_for_status()

                data = response.json()
                articles = data.get("articles", [])

                if articles:
                    # Display articles
                    for idx, article in enumerate(articles, 1):
                        with st.container():
                            col_left, col_right = st.columns([4, 1])

                            with col_left:
                                st.markdown(f"### {idx}. {article['title']}")
                                st.write(article["summary"])
                                st.caption(
                                    f"📍 {article['source']} | 🔗 [Read Original]({article['url']})"
                                )

                            with col_right:
                                score = article["relevance_score"]
                                st.metric(
                                    "Relevance",
                                    f"{score:.0%}",
                                )
                                if article.get("from_cache"):
                                    st.info("💾 Cached", icon="ℹ️")

                            st.divider()
                else:
                    st.warning("No articles found")

            except requests.exceptions.ConnectionError:
                st.error(f"❌ Cannot connect to API at {API_URL}")
                st.info("Make sure the backend is running and reachable from the frontend container.")
            except requests.exceptions.ReadTimeout:
                st.error(
                    f"⏱️ Request timed out after {NEWS_TIMEOUT_SECONDS}s while processing news."
                )
                st.info("Try fewer articles (1-3) or click refresh again after cache warms up.")
            except Exception as e:
                st.error(f"Error: {e}")
    else:
        st.caption("Click Refresh to load news.")

# ============= TAB 2: Custom Article =============

with tab2:
    st.subheader("Summarize a Custom Article")

    with st.form("article_form"):
        title = st.text_input("Article Title", placeholder="Enter article title")
        description = st.text_area(
            "Article Content",
            placeholder="Paste article content here...",
            height=200,
        )
        url = st.text_input("Article URL", placeholder="https://example.com/article")
        source = st.text_input("Source", value="manual")

        submitted = st.form_submit_button("📝 Summarize", use_container_width=True)

        if submitted and title and description:
            with st.spinner("Generating summary..."):
                try:
                    response = requests.post(
                        f"{API_URL}/summarize",
                        json={
                            "article": {
                                "title": title,
                                "description": description,
                                "url": url,
                                "source": source,
                            },
                            "user_interests": user_interests,
                        },
                        timeout=(10, SUMMARIZE_TIMEOUT_SECONDS),
                    )
                    response.raise_for_status()

                    result = response.json()

                    # Display result
                    st.success("✅ Summary generated!")
                    st.markdown(f"### {result['title']}")
                    st.info(result["summary"])

                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Relevance Score", f"{result['relevance_score']:.0%}")
                    with col2:
                        st.metric("Source", result["source"])
                    with col3:
                        cache_status = "✅ Cached" if result["from_cache"] else "📝 Fresh"
                        st.metric("Status", cache_status)

                    if result["url"]:
                        st.markdown(f"[Read Original]({result['url']})")

                except requests.exceptions.ReadTimeout:
                    st.error(
                        f"⏱️ Summarization timed out after {SUMMARIZE_TIMEOUT_SECONDS}s."
                    )
                except Exception as e:
                    st.error(f"Error: {e}")
        elif submitted:
            st.warning("Please fill in all fields")

# ============= TAB 3: Analytics =============

with tab3:
    st.subheader("📊 System Analytics")

    col1, col2, col3 = st.columns(3)

    try:
        # Health check
        health = requests.get(f"{API_URL}/health", timeout=5).json()

        with col1:
            ollama_status = "✅ Online" if health["services"]["ollama"] else "❌ Offline"
            st.metric("Ollama Status", ollama_status)

        with col2:
            redis_status = "✅ Online" if health["services"]["redis"] else "❌ Offline"
            st.metric("Redis Status", redis_status)

        with col3:
            agent_status = "✅ Ready" if health["services"]["agent_graph"] else "⚠️ Error"
            st.metric("Agent Graph", agent_status)

        st.divider()

        # Cache statistics
        st.subheader("Cache Statistics")
        try:
            cache_stats = requests.get(f"{API_URL}/cache/stats", timeout=5).json()
            st.json(cache_stats)
        except Exception as e:
            st.warning(f"Could not fetch cache stats: {e}")

    except Exception as e:
        st.error(f"Could not reach API: {e}")
        st.info("Make sure the backend is running!")

    # Configuration info
    st.subheader("Configuration")
    st.info(
        f"""
    **Connected to:** {API_URL}
    **User ID:** {user_id}
    **Interests:** {', '.join(user_interests)}
    """
    )
