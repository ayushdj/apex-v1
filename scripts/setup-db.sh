#!/bin/bash
# Adds the uniqueness rules to the database named in backend/coach/.env.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
bash ../../scripts/install.sh
.venv/bin/python -m app.commands.setup_db
