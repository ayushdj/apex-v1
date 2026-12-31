#!/bin/bash
# Checks how the real model behaves, using a temporary database.
# Usage: bash scripts/live-check.sh [all|replies|planning|health|lifts|progress|weekly]
# "all" leaves out weekly, which sets the clock to a Sunday.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
bash ../../scripts/install.sh
bash ../../scripts/with-temp-db.sh bash -c \
  'MONGODB_URI="$TEMP_MONGODB_URI" MONGODB_DB=live_check .venv/bin/python -m tests.live_check "$@"' _ "$@"
