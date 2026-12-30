#!/bin/bash
# Starts the API at http://127.0.0.1:8000. Set PORT to use another port.
# Only this computer can reach it, which is enough for the iPhone simulator.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
bash ../../scripts/install.sh
bash ../../scripts/with-db.sh .venv/bin/python -m uvicorn app.main:app \
  --host 127.0.0.1 --port "${PORT:-8000}" --reload --reload-dir app
