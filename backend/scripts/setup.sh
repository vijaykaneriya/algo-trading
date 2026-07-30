#!/usr/bin/env bash
# setup.sh — Run once to bootstrap the backend dev environment

set -e

echo "▶ Creating virtual environment..."
python3 -m venv .venv

echo "▶ Activating and installing dependencies..."
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev]"

echo "▶ Setting up .env if not present..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "  ⚠  Created .env from template — fill in your credentials!"
fi

echo ""
echo "✅ Setup complete!"
echo "   Activate venv : source .venv/bin/activate"
echo "   Start server  : uvicorn main:app --reload"
echo "   Open docs     : http://localhost:8000/docs"
