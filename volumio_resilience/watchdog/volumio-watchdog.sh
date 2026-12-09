#!/bin/bash
# Volumio HTTP liveness watchdog (installed as /usr/local/sbin/volumio-watchdog.sh).
#
# Runs every 60s from volumio-watchdog.timer. Probes getState on :3000 with a
# short timeout. After 3 consecutive misses it lazy-unmounts every hung NAS
# share under /mnt/NAS (so a restarted Volumio does not re-hang on the same
# dead mount) and restarts volumio.service.
set -u

STATE_FILE=/run/volumio-watchdog.fails
MISS_LIMIT=3
FAILS=0
[ -f "$STATE_FILE" ] && FAILS=$(cat "$STATE_FILE" 2>/dev/null || echo 0)

code=$(curl -sS -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:3000/api/v1/getState 2>/dev/null || echo 000)
if [ "$code" = "200" ]; then
  [ "$FAILS" != "0" ] && rm -f "$STATE_FILE"
  exit 0
fi

FAILS=$((FAILS + 1))
echo "$FAILS" > "$STATE_FILE"
logger -t volumio-watchdog "getState failed (http=$code, consecutive=$FAILS/$MISS_LIMIT)"

if [ "$FAILS" -ge "$MISS_LIMIT" ]; then
  rm -f "$STATE_FILE"
  awk '$2 ~ /^\/mnt\/NAS\// && ($3 ~ /^nfs/ || $3 == "cifs") {print $2}' /proc/mounts | while read -r mp; do
    logger -t volumio-watchdog "lazy-unmounting $mp before restart"
    umount -l "$mp" 2>/dev/null || true
  done
  logger -t volumio-watchdog "restarting volumio.service after $MISS_LIMIT consecutive failures"
  systemctl restart volumio
fi
