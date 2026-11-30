#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ -f .env ]; then set -a; source .env; set +a; fi
if [ ! -d frontend/dist ]; then echo 'Build frontend first: cd frontend && npm ci && npm run build'; exit 1; fi
exec python -m uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}"
