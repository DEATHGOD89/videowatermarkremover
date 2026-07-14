#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

echo "=== Video Watermark Remover Setup ==="

check_command() {
    if ! command -v "$1" &> /dev/null; then
        echo "Error: $1 is required but not installed."
        exit 1
    fi
}

check_command python3
check_command ffmpeg
check_command pip3

echo "[1/3] Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

echo "[2/3] Installing dependencies..."
pip install --upgrade pip
if [ -f requirements/prod.txt ]; then
    pip install -r requirements/prod.txt
fi
if [ -f requirements/dev.txt ]; then
    pip install -r requirements/dev.txt
fi

echo "[3/3] Setting up config..."
if [ ! -f config/default.yaml ]; then
    echo "Warning: config/default.yaml not found"
fi
if [ ! -f .env ]; then
    cp .env.example .env 2>/dev/null || true
    echo "Created .env from .env.example"
fi

echo ""
echo "Setup complete! Run: python main.py <input.mp4> --auto-detect"
