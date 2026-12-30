#!/bin/bash
# Signs in with Google from a browser and prints a token for trying the API.
# Start the API first, with scripts/serve.sh.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
bash ../../scripts/install.sh
.venv/bin/python -m app.commands.sign_in
