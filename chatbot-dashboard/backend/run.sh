#!/bin/bash
# RAG Backend Startup Script

echo "🚀 Starting RAG Chatbot Backend..."

# Create .env if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please configure .env with your settings (API keys, database URL)"
fi

# Create necessary directories
mkdir -p uploads
mkdir -p data/chroma_db

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Install/update dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt

# Run database migrations (if needed)
echo "🗄️  Initializing database..."
# alembic upgrade head  # Uncomment when migrations are set up

# Start FastAPI server
echo "✅ Starting FastAPI server on http://localhost:8000"
uvicorn main:app --reload --host 0.0.0.0 --port 8000
