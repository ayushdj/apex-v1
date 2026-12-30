#!/bin/bash
# Runs every test: the app's, then the backend's against a temporary database.
# None of them call a model or Google. Anything after the command goes to pytest.
set -euo pipefail
cd "$(dirname "$0")/../mobile"
npm install --no-audit --no-fund --silent
npm run --silent check
npm test --silent
cd ../backend/coach
bash ../../scripts/install.sh
bash ../../scripts/with-temp-db.sh .venv/bin/python -m pytest "$@"
