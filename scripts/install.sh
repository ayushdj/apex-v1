#!/bin/bash
# Installs the backend's packages into backend/coach/.venv.
set -euo pipefail
cd "$(dirname "$0")/../backend/coach"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements-dev.txt -c requirements.lock
