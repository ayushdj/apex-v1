#!/bin/bash
# Shows how many people used Apex each day and week, from the database named in
# backend/coach/.env.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
bash ../../scripts/install.sh
.venv/bin/python -m app.commands.active_users
