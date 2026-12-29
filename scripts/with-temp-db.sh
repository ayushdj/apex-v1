#!/bin/bash
# Runs a command with a temporary MongoDB in Docker, then deletes the database.
# The command gets its address in TEMP_MONGODB_URI.
set -euo pipefail
docker info >/dev/null 2>&1 || { echo "Docker isn't running. Open Docker Desktop, then try again."; exit 1; }

# A one-member replica set, because saving a plan uses a transaction.
# MongoDB 7, because 8 won't start on some Docker Desktop kernels (SERVER-121912).
ID=$(docker run -d --tmpfs /data/db -p 127.0.0.1::27017 mongo:7 --replSet rs0)
trap 'docker rm -f "$ID" >/dev/null' EXIT

ready=""
for _ in $(seq 40); do
  [ "$(docker inspect -f '{{.State.Running}}' "$ID")" = true ] || break
  if docker exec "$ID" mongosh --quiet --eval '
    try { rs.status() } catch (e) { rs.initiate({_id: "rs0", members: [{_id: 0, host: "localhost:27017"}]}) }
    if (!db.hello().isWritablePrimary) quit(1)' >/dev/null 2>&1; then ready=1; break; fi
  sleep 1
done
[ -n "$ready" ] || { echo "The temporary database didn't start."; docker logs --tail 20 "$ID"; exit 1; }

PORT=$(docker port "$ID" 27017/tcp | head -1 | sed 's/.*://')
TEMP_MONGODB_URI="mongodb://127.0.0.1:$PORT/?directConnection=true" "$@"
