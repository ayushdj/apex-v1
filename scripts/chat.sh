#!/bin/bash
# Chat with the agent in the terminal.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
bash ../../scripts/install.sh
bash ../../scripts/with-db.sh .venv/bin/python -m app.commands.chat
