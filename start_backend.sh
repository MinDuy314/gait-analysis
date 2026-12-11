#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$PROJECT_DIR"
cd "$PROJECT_DIR"

echo "Starting Gait Analysis Backend on http://127.0.0.1:8000 ..."
exec "$PROJECT_DIR/.venv/bin/python" -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --reload
