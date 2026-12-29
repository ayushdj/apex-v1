#!/bin/bash
# Builds the app and opens it in the iPhone simulator. Start the server first,
# with scripts/serve.sh.
set -euo pipefail
cd "$(dirname "$0")/../mobile"
[ -f .env ] || { echo "Copy mobile/.env.example to mobile/.env and fill it in."; exit 1; }
export LANG=en_US.UTF-8  # CocoaPods needs it
npm install --no-audit --no-fund
npx expo run:ios "$@"
