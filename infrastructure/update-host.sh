#!/bin/bash
# Update a running TenderGuru host in place (no instance replacement, data volume untouched).
# Run as root on the instance, for example from Systems Manager Run Command:
#   curl -fsSL https://raw.githubusercontent.com/MrxHidden7/tenderguru/main/infrastructure/update-host.sh | ENABLE_SYNC=1 bash
#
# What it does, in order: back up the database, download the chosen branch, build a new image, make sure the in-app
# key store has a master key, swap the container, check health and roll back to the previous image if it fails.
#
# Options (environment variables):
#   REPO=owner/name   GitHub repository to deploy from (default MrxHidden7/tenderguru; must be public)
#   REF=main          branch to deploy
#   ENABLE_ENGINE=1   start durable collectors (default); 0 retains legacy deployment
#   ENABLE_SYNC=1     legacy timer only when ENABLE_ENGINE=0
set -euo pipefail

REPO=${REPO:-MrxHidden7/tenderguru}
REF=${REF:-main}
TS=$(date +%Y%m%d%H%M%S)
ENVFILE=/opt/tenderguru/service.env
cd /opt/tenderguru

echo "== backup"
docker exec tenderguru python -c 'import sqlite3; s=sqlite3.connect("/data/tenderguru.sqlite3"); d=sqlite3.connect("/data/backup.sqlite3"); s.backup(d); d.close(); s.close()'
docker cp tenderguru:/data/backup.sqlite3 "/opt/tenderguru/backup-$TS.sqlite3"
ls -l "/opt/tenderguru/backup-$TS.sqlite3"

echo "== download $REPO@$REF"
curl -fsSL -o "src-$TS.zip" "https://github.com/$REPO/archive/refs/heads/$REF.zip"
mkdir "src-$TS"
unzip -q "src-$TS.zip" -d "src-$TS"
cd "src-$TS"/*/

echo "== build"
docker build -t tenderguru:new .
if [ "${ENABLE_ENGINE:-1}" = 1 ]; then
  docker build -f Dockerfile.worker -t tenderguru-worker:release .
fi

# The in-app Claude key store needs TENDERGURU_MASTER_KEY. Generate it once, on this host, straight into the 0600 env
# file: it is never printed. Keep it with your backups: without it stored keys cannot be decrypted.
if ! grep -q '^TENDERGURU_MASTER_KEY=' "$ENVFILE"; then
  echo "== creating master key"
  (umask 077; docker run --rm tenderguru:new python -c 'from cryptography.fernet import Fernet; print("TENDERGURU_MASTER_KEY=" + Fernet.generate_key().decode())' >> "$ENVFILE")
fi

echo "== swap container"
docker tag tenderguru:release tenderguru:previous
docker tag tenderguru:new tenderguru:release
RUN="docker run -d --name tenderguru --restart unless-stopped -p 8000:8000 --env-file $ENVFILE -v tenderguru-data:/data tenderguru:release"
docker stop tenderguru
docker rm tenderguru
$RUN
sleep 12
if curl -fsS http://localhost:8000/api/health; then
  echo; echo "API_OK"
else
  echo "HEALTH_FAILED: rolling back to the previous image"
  docker rm -f tenderguru
  docker tag tenderguru:previous tenderguru:release
  $RUN
  exit 1
fi

echo "== reminder timer"
install -m 0644 infrastructure/tenderguru-notify.* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now tenderguru-notify.timer

echo "== nightly backup timer"
install -m 0755 infrastructure/offsite-backup.sh /opt/tenderguru/   # the backup service calls it, so it must exist first
install -m 0644 infrastructure/tenderguru-backup.* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now tenderguru-backup.timer
systemctl start --no-block tenderguru-backup.service

echo "== off-server backup script and health monitor"
install -m 0755 infrastructure/offsite-backup.sh infrastructure/monitor.sh /opt/tenderguru/
install -m 0644 infrastructure/tenderguru-monitor.* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now tenderguru-monitor.timer

if [ "${ENABLE_ENGINE:-1}" = "1" ]; then
  if ! SKIP_WORKER_BUILD=1 bash infrastructure/start-workers.sh; then
    echo 'WORKERS_FAILED: restoring previous API image' >&2
    docker rm -f tenderguru
    docker tag tenderguru:previous tenderguru:release
    $RUN
    exit 1
  fi
elif [ "${ENABLE_SYNC:-0}" = "1" ]; then
  echo "== district sync timer"
  install -m 0644 infrastructure/tenderguru-sync.* /etc/systemd/system/
  systemctl daemon-reload
  systemctl enable --now tenderguru-sync.timer
  systemctl start --no-block tenderguru-sync.service
  systemctl list-timers tenderguru-sync.timer --no-pager
fi
echo 'DEPLOY_OK'
docker ps --filter name=tenderguru
