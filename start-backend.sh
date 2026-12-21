#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/backend"
exec ./.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
