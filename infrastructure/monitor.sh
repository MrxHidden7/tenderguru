#!/bin/bash
# Runs every 5 minutes from tenderguru-monitor.timer, as root on the host.
# The checks themselves (stale sync, old backup, full disk, ...) run inside the container: python -m services.api.monitor.
# This wrapper covers the case the container cannot: the container is down or not answering. It then alerts once to
# TENDERGURU_ALERT_WEBHOOK (from /opt/tenderguru/service.env) and again after a day, and says so when the site is back.
ENVFILE=/opt/tenderguru/service.env
FLAG=/var/tmp/tenderguru-down

docker exec tenderguru python -m services.api.monitor check
code=$?
if [ "$code" -eq 0 ]; then
  if [ -e "$FLAG" ]; then rm -f "$FLAG"; message="TenderGuru is back: the container answers again."; else message=""; fi
elif [ "$code" -eq 3 ]; then
  exit 3                                   # problems found; the container already alerted
else
  if curl -fsS --max-time 10 http://localhost:8000/api/health >/dev/null 2>&1; then
    exit 0                                 # the site answers; only the monitor command failed to start
  fi
  echo "TenderGuru is not answering (monitor exit code $code)." >&2
  if [ -e "$FLAG" ] && [ -z "$(find "$FLAG" -mmin +1440 2>/dev/null)" ]; then exit 1; fi
  touch "$FLAG"
  message="TenderGuru is DOWN: the container is not answering on the server. Check docker ps and docker logs tenderguru."
fi

if [ -n "${message:-}" ]; then
  hook=$(grep '^TENDERGURU_ALERT_WEBHOOK=' "$ENVFILE" 2>/dev/null | head -n1 | cut -d= -f2- | tr -d '"')
  case "$hook" in
    https://*) curl -fsS --max-time 15 -X POST -H 'Content-Type: application/json' \
                 -d "{\"text\":\"$message\",\"content\":\"$message\"}" "$hook" >/dev/null || echo "alert webhook failed" >&2 ;;
    *) echo "$message (no TENDERGURU_ALERT_WEBHOOK set)" >&2 ;;
  esac
fi
[ "$code" -eq 0 ] || exit 1
