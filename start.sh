#!/bin/bash
# OmniCore-AI local launcher: starts the backend in the background and
# runs the frontend dev server (the exposed preview port) in the foreground.
#
# Usage:  ./start.sh   (optionally: BACKEND_PORT=8000 FRONTEND_PORT=5173)
set -euo pipefail

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
ROOT="$(cd "$(dirname "$0")" && pwd)"

# 1. Start backend server in background
cd "$ROOT"
python3 -m uvicorn main:app --host 0.0.0.0 --port "$BACKEND_PORT" &
BACKEND_PID=$!

# 2. Start frontend server (this is the port exposed for preview)
cd "$ROOT/web_ui"
if [ ! -d node_modules ]; then
  echo "Installing frontend dependencies..."
  npm install
fi
npm run dev -- --host 0.0.0.0 --port "$FRONTEND_PORT"

# Cleanup on exit
trap "kill $BACKEND_PID 2>/dev/null || true" EXIT
