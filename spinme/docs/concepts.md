# Concepts (KV, boot, Log, authority)

## Authority

While fabric tickets are in play, those **todos are the design source of
truth** for both these docs and the code. Update the matching file under
[`docs/`](README.md) and the implementation to match the todo (Body / Notes /
WorkItems), not the reverse.

| Ticket | Owns (design) |
|--------|----------------|
| `todo:afc1dc50` (done) | Dead-simple KV layout + allocator, boot roster/load/`init`/`exit`, USB-only base loader, Net HTTP REST KV set / OTA payloads. Host path shipped; ELF map still a stub |
| `todo:15b92eaa` (done) | Log TaskActor baseline (sample/buffer/off-device drain), universal `ta_all_*`, Net NTP; **consumes** KV |
| `todo:cff5c240` | Test `get_debug`, QuLog PSRAM three-ring store, RFC-5424 TCP drain with ACK-advanced heads; HTTP path lowercasing |
| `todo:b946f61f` | **Lose monolithic Net.** One TaskActor per protocol (Http, Ntp, QuLog/Rfc5424, Mpd, ...); each owns its select/state-machine fds |

Later, if code drifts from a closed ticket, **sync these docs to the code**
(as-built fidelity). Do not treat a stale doc as design authority over an
open ticket.

Shipped baseline: host C99 suite + Waveshare TaskActor boot
(`todo:3135a46a`, merged). Directional PLAN (Rotary / MPDVolume /
Init/Config bring-up): [`../PLAN.md`](../PLAN.md). Sibling docs:
[`events-and-plumbing.md`](events-and-plumbing.md),
[`taskactors.md`](taskactors.md),
[`isr-and-flows.md`](isr-and-flows.md),
[`host-map-and-gaps.md`](host-map-and-gaps.md). Host how-to:
[`../host/README.md`](../host/README.md). Board smoke:
[`../host/SMOKE.md`](../host/SMOKE.md).

## KV image and boot (`todo:afc1dc50` + `todo:720ac539` KvConfig)

One writable KV image, owned by the **KvConfig** TaskActor
(`ta_kvconfig_start`), prepopulated by `ta_kv_install_factory`. Items are a
packed little-endian linked list kept **sorted by key**. `next` is a byte
offset from the image base (need not be adjacent). 0 means empty or end; a
4-byte head at offset 0 holds the first pointer. New items use first-fit
holes; there is no compacting GC.

Each item: `uint32 packed` (`keylen:8 | vallen:20 | type:4`, low to high),
`uint32 next`, then `key[keylen]` and `value[vallen]`. Item size is
`8 + keylen + vallen`. Types (`TA_KV_VTYPE_*`): bool, int, str, blob,
executable, bitmap. Untyped `ta_kv_put` stores a blob. Typed helpers and
`ta_kv_put_typed` set the discriminant. Actor events: `KvGet` / `KvSet`
(form fields `key`, `type`, `value`) / `KvList` (comma-separated keys) /
`KvDelete`.

`actors_to_start` is newline-separated actor names. Each name is also a key
whose blob is that actor's image. The base bin loader stays USB-only. The
image init loader is `ta_boot_from_kv`: roster, blob, stub load (non-empty
blob; ELF map not yet), `ta_actor_init`. `ta_actor_exit` is the inverse
(stop the loop, unregister). `ta_boot_exit_all` then boot again is the reload.

**Direction (`todo:b946f61f`):** split the monolithic `Net` socket owner into
per-protocol TaskActors (Http, Ntp, QuLog, Mpd, ...). As-built: `Net` still
owns Volumio `player_http`, SNTP setup, mDNS, and log-drain wire I/O; a
separate **`http`** actor (`TA_HTTP_NAME`, registry `"http"`) registers first
and, on device, runs `ta_http_listen.cpp` (`WiFiServer` :80) which calls
`ta_net_http_handle_request` from `host/event/ta_net_http_event.c`.

**KV over HTTP:** `ta_net_kv_http_put` parses `PUT /kv/<key>` + body into
`ta_kv_put` (tested in `host/tests/local/test_net_kv_http.c`). The live :80
gateway handler still accepts **`POST /event/...` only**; wiring `PUT /kv`
through the listener is an open integration step before OTA scripts succeed
on-device without a side channel.

**Device boot today:** `ta_device_boot` uses sync `ta_init_add_entry` +
`ta_init_run_entries` (Logger, KvConfig, Draw, Net, http, Scheduler,
Controller, MPD/Sonos, test, Log). It does **not** call `ta_boot_from_kv` yet.
**Host/tests:** `ta_boot_from_kv` walks the KV `actors_to_start` roster.

Factory `ta_kv_install_factory` seeds `actors_to_start` with `Draw` and `Net`
only (stub blobs `draw-v1` / `net-v1`) plus runtime config keys via
`ta_runtime_cfg_put_factory`.

Inbound HTTP (port 80): `POST /event/<taskactor>/<eventname>`. Path segments
are ASCII-lowercased before registry lookup (`test`, `http`, `net`, `kvconfig`,
`Log`, ... -- see each actor's `list_events` offer).
Query and/or form body are parsed as `x-www-form-urlencoded` (body keys
override query). Handler enqueues the event with a fresh `session_id`, blocks
up to `TA_TIMEOUT_SHORT_MS` (2s) for `TA_EV_NET_HTTP_REPLY` or a large blob
offer, and returns that status/body; unknown actor -> 404; incomplete / no
reply within TIMEOUT_SHORT -> HTTP 201 (`accepted`). Deferred answer retrieve
(KV) is out of scope for now. mDNS advertises hostname `spinme` (`.local`) on
`ALL_PERFORM_INIT` and on a Scheduler-timed `NetMdnsAdvertise` refresh.

Host CLI: `spinmecli --hostname spinme.local event <actor> <event> [k=v ...]`
(`host/scripts/spinmecli`) POSTs taskevent form bodies to
`/event/<actor>/<event>`. `spinmecli event <actor> --list` POSTs
`list_events` (`TA_EV_LIST_EVENTS`); every TaskActor offers a comma-separated
slug list (HTTP 200). `spinmecli event <actor> <event> --help` is local only:
it prints the Python `taskevent` class fields / kinds and does not contact the
device. `spinmecli task list` POSTs `list_tasks` then `list_events` for each
actor and prints one line per task: `name: slug, slug, ...`.

`POST /event/controller/debugall` fans out `DebugStatus` to every registered
actor; Controller list-aggregates replies into the HTTP body (200 if complete
within TIMEOUT_SHORT, else 201).

Test (`test`) offers `get_debug`: `POST /event/test/get_debug` builds a blob
via `ta_debug_build_get_debug` (`w`/`h`/`fmt=pack66`/`px_n`/`logs` header,
optional base pack66 pixels, merged `ta_log_rings` text). Large bodies use the
HTTP blob offer path (`todo:cff5c240` extends rings-on-PSRAM + TCP ACK polish).

Example (device or host stub with fabric up):

```text
curl -sS -X POST http://spinme.local/event/test/get_debug -d ''
```

## Log plumbing (`todo:15b92eaa` + `todo:cff5c240`)

Two registry faces -- do not conflate them:

| Name | Source | Role |
|------|--------|------|
| `Logger` | `host/actor/ta_logger.c` | Queued `TA_EV_LOG` (`ta_logger_emit`); per-severity DROP / NVM / EXTERNAL policy; device fabric task calls `ta_logger_drain` (stderr on host when EXTERNAL). |
| `Log` | `host/actor/ta_log_accept.c` | Three-ring store (`ta_log_rings`), QuLog drain via `TA_EV_NET_LOG_DRAIN` handled on **Net**, ACK on `TA_EV_NET_LOG_DRAIN_ACK`; reads `logtarget` / `log_receiver_url` from KV on `TA_EV_ALL_PERFORM_INIT`. |

`ta_all_broadcast_perform_init(src)` posts `TA_EV_ALL_PERFORM_INIT` to every
registered actor; async KV copy replies use `TA_EV_ALL_INFORM_RESULT`
(`ta_kv_actor_get` from Log loads the drain URL).

Rings: ERROR / WARN / INFO-and-below circular arenas (`ta_log_rings.c`).
Default total caps 128+128+256 KiB when `log_buffer_kb` is unset; host unit
tests use `ta_log_set_buffer_kb` for smaller arenas. Device PSRAM mapping is
still gated on `todo:cff5c240`. Repeat compression and overrun WARN
(`log overrun`) are as-built. Drain batches RFC-5424-ish lines
(`ta_log_format_syslog`) and posts `TA_EV_NET_LOG_DRAIN` to Net; heads advance
only after `ta_log_rings_ack_through` on ACK. Empty-ring cadence uses
`log_cadence_s` (factory default 300 s) via `ta_log_on_empty_tick`.

Example: capture + drain from debug chrome (6 oclock hit):

```c
(void)ta_log_accept_level(TA_LOG_LEVEL_INFO, now_ms, "wifi up");
(void)ta_log_dump(now_ms);  /* -> Net drain + Log ACK */
```

## Future directions (PLAN)

From [`../PLAN.md`](../PLAN.md); not shipped unless marked above.

- **Config/NVM facade:** PLAN's copy-out `Get`/`Put`/`Delete` through a Config
  actor policy layer; as-built peers call `ta_kv_*` or KvConfig events directly.
- **Logger TaskActor:** PLAN aggregates lines to NVM or external receivers;
  as-built Logger is a small queue + policy stub; durable QuLog path is **Log**
  + Net drain.
- **Piecemeal actor boot on device:** `ta_boot_from_kv` + roster-driven
  `ta_actor_init` threads replace the fixed `ta_init_add_entry` list; ELF map
  still stub.
- **Http owns REST:** `PUT /kv` and POST share one select machine under the
  Http actor (`todo:b946f61f`).
- **Net-owned NTP as product timesource:** PLAN wants wall clock from Net/SNTP
  without Volumio `getState` time; Draw still uses `time()` after
  `ta_net_sntp_after_wifi` (device smoke open on `todo:15b92eaa`).

