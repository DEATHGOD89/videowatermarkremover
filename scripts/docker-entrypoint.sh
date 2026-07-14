#!/usr/bin/env bash
set -euo pipefail

if [ $# -eq 0 ]; then
    echo "Usage: docker-entrypoint.sh <input.mp4> [options]"
    echo ""
    echo "Examples:"
    echo "  docker-entrypoint.sh input.mp4 -o output.mp4 --auto-detect"
    echo "  docker-entrypoint.sh input.mp4 -m opencv -p 100 50 200 80"
    exit 1
fi

exec python /app/main.py "$@"
