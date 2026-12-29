#!/bin/bash
# Shows the answers people reported in the database named in backend/.env.
set -euo pipefail
cd "$(dirname "$0")/../backend"
bash ../scripts/install.sh
.venv/bin/python -m app.reports
