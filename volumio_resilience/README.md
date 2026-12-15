# volumio_resilience

Goal: a dead external server (NAS, network share) must not freeze the miniDSP
SHD's Volumio. Web UI, API and radio all went dark because the Node process
blocked on a hung NFS mount, and nothing recovered it.

Ticket: `todo:a91b075c`.

## What the patch changes

Applied to the installed Volumio backend (`/volumio/app`) by `apply_resilience.py`:

- NAS mounts (`networkfs/index.js`): NFS gets `timeo=15,retrans=2,retry=0`
  unless the share already sets them. CIFS gets `echo_interval=10`. The stock
  kernel default (`timeo=600`) means minutes per blocked call.
- Mount check: no `fs.existsSync()` on a share mountpoint, which blocks on a
  hung mount. Uses `/proc/mounts` plus a directory listing of `/mnt/NAS`.
- Share size (`df`) lookup: 3 second timeout.
- MPD client (`mpd/index.js`): reconnects after `end` or `error` instead of
  hanging every browse on a dead socket.
- `mpc rescan`: 5 second timeout.

Every patched file is backed up once to `<file>.bak-resilience`.

## Liveness watchdog

`watchdog/` installs `volumio-watchdog.timer` (every 60s). It probes
`getState` on `:3000`. After 3 misses in a row it lazy-unmounts hung
`/mnt/NAS` shares and restarts `volumio.service`.

## Deploy and test

```bash
make test                                  # fast, local
make deploy-shd SHD_PASS=...               # patch + watchdog + verify on SHD
```

The deploy is idempotent. It fails unless `getState` and radio browse both
return HTTP 200 after the restart.

## Rollback (on the SHD)

```bash
systemctl disable --now volumio-watchdog.timer
rm -f /etc/systemd/system/volumio-watchdog.{service,timer} /usr/local/sbin/volumio-watchdog.sh
systemctl daemon-reload
cp /volumio/app/plugins/system_controller/networkfs/index.js.bak-resilience /volumio/app/plugins/system_controller/networkfs/index.js
cp /volumio/app/plugins/music_service/mpd/index.js.bak-resilience /volumio/app/plugins/music_service/mpd/index.js
systemctl restart volumio
```
