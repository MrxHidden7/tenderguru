#!/bin/bash
# Run from the checked-out release directory as root. Reuse the API's data mounts;
# no public Redis port, queue purge, AWS resource creation, or database migration.
set -euo pipefail
ENVFILE=${TENDERGURU_ENVFILE:-/opt/tenderguru/service.env}
CONCURRENCY=${TENDERGURU_WORKER_CONCURRENCY:-1}
[[ "$CONCURRENCY" =~ ^[1-4]$ ]] || { echo 'Worker concurrency must be 1..4' >&2; exit 1; }
exec 9>"${TENDERGURU_WORKER_LOCK:-/var/lock/tenderguru-workers.lock}"
flock -n 9 || { echo 'Another worker deployment is running' >&2; exit 1; }
test -f "$ENVFILE"
API_READY=0
for ATTEMPT in $(seq 1 12); do
  if curl -fsS http://localhost:8000/api/catalogue-status >/dev/null; then API_READY=1; break; fi
  sleep 5
done
[ "$API_READY" = 1 ]
if [ "${SKIP_WORKER_BUILD:-0}" != 1 ]; then
  docker build -f Dockerfile.worker -t tenderguru-worker:release .
fi
docker network inspect tenderguru-engine >/dev/null 2>&1 || docker network create tenderguru-engine >/dev/null
docker volume create tenderguru-redis-data >/dev/null
if ! docker container inspect tenderguru-redis >/dev/null 2>&1; then
  docker run -d --name tenderguru-redis --restart unless-stopped --network tenderguru-engine \
    -v tenderguru-redis-data:/data redis:7-alpine redis-server --appendonly yes --maxmemory-policy noeviction >/dev/null
else
  docker start tenderguru-redis >/dev/null
fi
REDIS_READY=0
for ATTEMPT in $(seq 1 12); do
  if docker exec tenderguru-redis redis-cli ping | grep -qx PONG; then REDIS_READY=1; break; fi
  sleep 2
done
[ "$REDIS_READY" = 1 ]
STAMP=$(date +%Y%m%d%H%M%S)
OLD_WORKER=0
OLD_BEAT=0
LEGACY=0
systemctl is-active --quiet tenderguru-sync.timer && LEGACY=1
rollback() {
  echo 'Worker startup failed; restoring previous collectors' >&2
  docker rm -f tenderguru-worker tenderguru-beat >/dev/null 2>&1 || true
  if [ "$OLD_WORKER" = 1 ]; then
    docker rename "tenderguru-worker-previous-$STAMP" tenderguru-worker
    docker start tenderguru-worker >/dev/null
  fi
  if [ "$OLD_BEAT" = 1 ]; then
    docker rename "tenderguru-beat-previous-$STAMP" tenderguru-beat
    docker start tenderguru-beat >/dev/null
  fi
  if [ "$LEGACY" = 1 ]; then systemctl start tenderguru-sync.timer; fi
}
# Preserve previous runtime containers for rollback before replacing them.
if docker container inspect tenderguru-worker >/dev/null 2>&1; then
  docker stop tenderguru-worker >/dev/null
  docker rename tenderguru-worker "tenderguru-worker-previous-$STAMP"
  OLD_WORKER=1
fi
if docker container inspect tenderguru-beat >/dev/null 2>&1; then
  docker stop tenderguru-beat >/dev/null
  docker rename tenderguru-beat "tenderguru-beat-previous-$STAMP"
  OLD_BEAT=1
fi
trap rollback ERR
systemctl stop tenderguru-sync.timer tenderguru-sync.service 2>/dev/null || true
# systemctl stopping docker exec may leave the Python collector inside the API.
# Terminate only those two legacy module commands; leave the API and its data intact.
docker exec -i tenderguru python - <<'PY'
from pathlib import Path
import os, signal
for path in Path('/proc').glob('[0-9]*/cmdline'):
    try:
        args = path.read_bytes().split(b'\0')
        if any(args[i] == b'-m' and args[i+1] in
               (b'services.api.all_sources', b'services.api.district_sources')
               for i in range(len(args)-1)):
            os.kill(int(path.parent.name), signal.SIGTERM)
    except (OSError, ProcessLookupError):
        pass
PY
for NAME in worker beat; do
  ARGS=(celery -A services.api.tasks:app "$NAME" --loglevel=INFO)
  if [ "$NAME" = worker ]; then ARGS+=("--concurrency=$CONCURRENCY");
  else ARGS+=(--schedule=/data/celerybeat-schedule); fi
  docker run -d --name "tenderguru-$NAME" --restart unless-stopped --network tenderguru-engine \
    --env-file "$ENVFILE" --env TENDERGURU_REDIS_URL=redis://tenderguru-redis:6379/0 \
    --volumes-from tenderguru:rw tenderguru-worker:release "${ARGS[@]}" >/dev/null
done
READY=0
for ATTEMPT in $(seq 1 12); do
  if docker exec tenderguru-worker celery -A services.api.tasks:app inspect ping --timeout=5 >/dev/null 2>&1 &&
     [ "$(docker inspect -f '{{.State.Running}}' tenderguru-beat)" = true ]; then
    READY=1; break
  fi
  sleep 5
done
[ "$READY" = 1 ]
# Disable the old timer permanently only after the new runtime is healthy.
systemctl disable tenderguru-sync.timer 2>/dev/null || true
trap - ERR
echo 'WORKERS_OK: bounded worker and hourly scheduler started on the existing catalogue'
