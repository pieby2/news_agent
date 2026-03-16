#!/bin/bash

# News Summarization Agent - Quick Start

set -e

echo "📰 News Summarization Agent - Setup"
echo "===================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "📋 Creating .env from template..."
    cp .env.example .env
    echo "✅ .env created"
fi

# Check if Docker is running
echo ""
echo "🐳 Checking Docker..."
if ! docker ps > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Build and start services
echo ""
echo "🚀 Starting services with Docker Compose..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to start..."
sleep 10

# Check Ollama
echo ""
echo "📡 Checking Ollama..."
if curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "✅ Ollama is ready"
    echo ""
    echo "📥 Pulling required models..."
    echo "   (This may take a few minutes on first run)"
    docker exec news-ollama ollama pull llama2 &
    docker exec news-ollama ollama pull nomic-embed-text &
    wait
else
    echo "⚠️  Ollama not responding - it may still be starting up"
fi

# Check other services
echo ""
echo "🔍 Service Status:"
echo "  - API: http://localhost:8000"
echo "  - Frontend: http://localhost:8501"
echo "  - Ollama: http://localhost:11434"
echo "  - Qdrant: http://localhost:6333"
echo "  - Redis: localhost:6379"
echo ""

echo "✅ Setup complete!"
echo ""
echo "📚 Next steps:"
echo "  1. Wait for models to download (2-5 minutes)"
echo "  2. Open http://localhost:8501 in your browser"
echo "  3. View API docs at http://localhost:8000/docs"
echo ""
echo "🛑 To stop: docker-compose down"
echo "📊 To view logs: docker-compose logs -f [service_name]"
