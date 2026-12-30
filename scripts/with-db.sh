#!/bin/bash
# Runs a command with the database in backend/coach/.env. If MONGODB_URI is empty, uses
# a temporary one that is deleted when the command ends.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
if [ -n "${MONGODB_URI:-}" ] || grep -qE '^MONGODB_URI=.+' .env 2>/dev/null; then
  exec "$@"
fi
echo "Using a temporary database. Nothing is kept after you quit."
bash ../../scripts/with-temp-db.sh bash -c \
  'MONGODB_URI="$TEMP_MONGODB_URI" MONGODB_DB=temporary "$@"' _ "$@"
