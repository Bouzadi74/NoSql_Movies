#!/bin/bash
# Quick start script for CineVault BigData

set -e

echo "🚀 CineVault BigData Quick Start"
echo "================================"

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

# Check if .env exists
if [ ! -f .env ]; then
    echo "📋 Creating .env from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your TMDB_API_KEY"
    echo "   nano .env"
    echo ""
    read -p "Press Enter once you've set your API key..."
fi

# Check if TMDB API key is set
if grep -q "your_tmdb_api_key_here" .env; then
    echo "❌ Please set TMDB_API_KEY in .env file"
    exit 1
fi

echo ""
echo "📦 Building Docker images..."
docker-compose build

echo ""
echo "🎬 Starting CineVault services..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to be ready..."
sleep 5

# Check health
echo ""
echo "🏥 Checking health..."
for i in {1..20}; do
    if curl -s http://localhost:8000/health > /dev/null; then
        echo "✅ Backend is healthy"
        break
    fi
    if [ $i -eq 20 ]; then
        echo "⚠️  Backend might not be fully ready, continuing anyway..."
    fi
    sleep 2
done

echo ""
echo "✅ CineVault is ready!"
echo ""
echo "📱 Access the application:"
echo "   • Frontend:  http://localhost:8501"
echo "   • API Docs:  http://localhost:8000/docs"
echo "   • HBase UI:  http://localhost:16010"
echo ""
echo "🛑 To stop the application:"
echo "   docker-compose down"
echo ""
echo "📚 For more info, see README.md"
