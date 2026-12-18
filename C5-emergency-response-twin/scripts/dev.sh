#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source "$ROOT/.venv/bin/activate"

if ! python -c "import fastapi, torch, uvicorn" 2>/dev/null; then
  pip install -r requirements.txt
fi

if [[ ! -f models/ecg_cnn.pt ]]; then
  echo "No CNN weights — training synthetic model..."
  python backend/train.py
fi

if [[ ! -d frontend/node_modules ]]; then
  (cd frontend && npm install)
fi

cleanup() {
  kill "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT

(cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000) &
BACKEND_PID=$!

(cd frontend && npm run dev) &
FRONTEND_PID=$!

echo
echo "Backend  http://127.0.0.1:8000/api/health"
echo "Metaverse http://127.0.0.1:5173"
echo "Ctrl-C to stop both."
wait
