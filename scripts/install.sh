#!/bin/bash
# Installs the backend's packages into backend/.venv.
set -euo pipefail
cd "$(dirname "$0")/../backend"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements-dev.txt -c requirements.lock
