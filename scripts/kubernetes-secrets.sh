#!/bin/bash
# Saves the database address and OpenRouter key in Kubernetes, as the Secret
# "apex-secrets". Asks for them, so they never land in a file or your history.
set -euo pipefail
cd "$(dirname "$0")/.."

CLUSTER=$(kubectl config current-context)
read -rp "Save the secrets in the cluster '$CLUSTER'? (y/n) " answer
[ "$answer" = y ] || { echo "Nothing was changed."; exit 1; }

read -rsp "Database address (MONGODB_URI): " MONGODB_URI; echo
read -rsp "OpenRouter key (OPENROUTER_API_KEY): " OPENROUTER_API_KEY; echo
[ -n "$MONGODB_URI" ] && [ -n "$OPENROUTER_API_KEY" ] || { echo "Both are needed. Nothing was changed."; exit 1; }

# Stay on the cluster that was confirmed, even if the current one changes.
kube() { kubectl --context "$CLUSTER" "$@"; }
kube apply -f deploy/namespace.yaml
# Passed through a pipe, because other programs can see a command's arguments.
export MONGODB_URI OPENROUTER_API_KEY
python3 -c '
import json, os
names = ["MONGODB_URI", "OPENROUTER_API_KEY"]
print(json.dumps({
    "apiVersion": "v1", "kind": "Secret", "type": "Opaque",
    "metadata": {"name": "apex-secrets", "namespace": "apex"},
    "stringData": {name: os.environ[name] for name in names},
}))' | kube apply --server-side --force-conflicts -f -

# A running server only reads its secrets when it starts.
if kube -n apex get deployment apex-server >/dev/null 2>&1; then
  kube -n apex rollout restart deployment apex-server
fi
