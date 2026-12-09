#!/bin/bash
# Deploy the Volumio resilience patch and liveness watchdog to the miniDSP SHD.
#
# Env:
#   SHD_HOST  default 192.168.88.39
#   SHD_USER  default volumiooem
#   SHD_PASS  required (SSH + sudo password for SHD_USER)
#
# Idempotent: a second run reports "already patched" and reinstalls the
# watchdog units. Exit status is non-zero if Volumio does not answer getState
# and radio browse with HTTP 200 after the restart.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
SHD_HOST="${SHD_HOST:-192.168.88.39}"
SHD_USER="${SHD_USER:-volumiooem}"
SHD_PASS="${SHD_PASS:-}"

if [ -z "$SHD_PASS" ]; then
  echo "SHD_PASS is required (SSH + sudo password for $SHD_USER)." >&2
  exit 1
fi
command -v expect >/dev/null || {
  echo "expect is required for password SSH to SHD" >&2
  exit 1
}

B64_APPLY=$(base64 < "$ROOT/apply_resilience.py" | tr -d '\n')
B64_WD_SH=$(base64 < "$ROOT/watchdog/volumio-watchdog.sh" | tr -d '\n')
B64_WD_SVC=$(base64 < "$ROOT/watchdog/volumio-watchdog.service" | tr -d '\n')
B64_WD_TMR=$(base64 < "$ROOT/watchdog/volumio-watchdog.timer" | tr -d '\n')

REMOTE_PRE="B64_APPLY='$B64_APPLY'
B64_WD_SH='$B64_WD_SH'
B64_WD_SVC='$B64_WD_SVC'
B64_WD_TMR='$B64_WD_TMR'"

REMOTE_BODY=$(cat <<'REMOTE'
set -euo pipefail
W=/tmp/volumio-resilience
mkdir -p "$W"
printf '%s' "$B64_APPLY" | base64 -d > "$W/apply_resilience.py"
printf '%s' "$B64_WD_SH" | base64 -d > "$W/volumio-watchdog.sh"
printf '%s' "$B64_WD_SVC" | base64 -d > "$W/volumio-watchdog.service"
printf '%s' "$B64_WD_TMR" | base64 -d > "$W/volumio-watchdog.timer"

echo "==> apply patch to /volumio/app"
python3 "$W/apply_resilience.py" /volumio/app

echo "==> syntax check patched Node files"
node --check /volumio/app/plugins/system_controller/networkfs/index.js
node --check /volumio/app/plugins/music_service/mpd/index.js

echo "==> install watchdog"
install -m 755 "$W/volumio-watchdog.sh" /usr/local/sbin/volumio-watchdog.sh
install -m 644 "$W/volumio-watchdog.service" /etc/systemd/system/volumio-watchdog.service
install -m 644 "$W/volumio-watchdog.timer" /etc/systemd/system/volumio-watchdog.timer
systemctl daemon-reload
systemctl enable --now volumio-watchdog.timer

echo "==> restart volumio and verify"
systemctl restart volumio
ok=0
for i in $(seq 1 60); do
  code=$(curl -sS -m 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:3000/api/v1/getState 2>/dev/null || true)
  if [ "$code" = "200" ]; then
    ok=1
    echo "getState http=200 try=$i"
    break
  fi
  sleep 1
done
[ "$ok" = "1" ] || { echo "FAIL: getState never returned 200"; exit 1; }

radio=$(curl -sS -m 8 -o /dev/null -w '%{http_code}' 'http://127.0.0.1:3000/api/v1/browse?uri=radio' 2>/dev/null || true)
echo "radio_browse http=$radio"
[ "$radio" = "200" ] || { echo "FAIL: radio browse not 200"; exit 1; }

systemctl is-active volumio
systemctl is-active volumio-watchdog.timer
REMOTE
)
REMOTE="$REMOTE_PRE
$REMOTE_BODY"
B64=$(printf '%s' "$REMOTE" | base64 | tr -d '\n')

echo "==> deploy to $SHD_USER@$SHD_HOST"
expect <<EOF
set timeout 300
spawn ssh -o StrictHostKeyChecking=no -o PreferredAuthentications=password -o PubkeyAuthentication=no \
  ${SHD_USER}@${SHD_HOST} "echo $SHD_PASS | sudo -S -p '' bash -lc 'echo $B64 | base64 -d | bash'"
expect {
  -re "(?i)password:" { send "$SHD_PASS\r"; exp_continue }
  eof
}
catch wait result
set code [lindex \$result 3]
if {\$code != 0} { exit \$code }
EOF
echo "OK deploy complete. Rollback: see README.md"
