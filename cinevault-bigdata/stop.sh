#!/bin/bash
# Stop and clean CineVault BigData

echo "🛑 Stopping CineVault BigData..."

if [ "$1" = "-v" ]; then
    echo "🗑️  Removing volumes..."
    docker-compose down -v
else
    docker-compose down
fi

echo "✅ Done!"
