#!/bin/bash
# Drafts next week for everyone it is time for (Sunday from 4 pm, where they are), in the
# database named in backend/coach/.env. Kubernetes does this by itself once deployed.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
bash ../../scripts/install.sh
.venv/bin/python -m app.commands.weekly_plans
