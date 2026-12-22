# Host file map and as-built gaps

Library sources live under four subdirs. Tests live under `spinme/tests/`, by subject:

| Path | Role |
|------|------|
| `../tests/<subject>/c/` | PC unit + goldens + layout demos (`test_compose_timed`: Viewport scroll + SwapShapes; `test_xy_timed_redraw`: digits 0-9 / letters a-j, bit-identical PNG vs `screenshots/xy_timed/`; `test_screenshots`: pixel RGB) |
| `../tests/ui/py/` | Python UI demos via `build/test_driver` |
| `../tests/ondevice/` | Post-flash/OTA: `POST /event/test/testrun` (alias `run_test`); `get_debug` |

Firmware `src/ta_host/` keeps flat symlink names into the library trees.

| Subdir | Area | Examples |
|--------|------|----------|
| `event/` | Envelope + domain event types | `ta_event.*`, `ta_draw_events.*`, `ta_net_events.*`, `ta_sched_events.*`, `ta_net_http_event.*` |
| `shape/` | Glass / layout / draw / PNG | `ta_draw_glass.*`, `ta_hit_dispatch.*`, `ta_wire.*`, `ta_shape_*`, `ta_uilayout.*`, `ta_pack66_png.*` |
| `actor/` | Actors + net backends | `ta_registry.*`, `ta_router.*`, `ta_controller.*`, `ta_kv_actor.*`, `ta_http_actor.*`, `ta_logger.*`, `ta_log_accept.*`, `ta_log_rings.*`, `ta_boot.*`, `ta_actor.*`, `ta_net_*`, `ta_net_kv_http.*`, `ta_all.*`, `ta_debug.*`, `ta_test_actor.*` |
| `base/` | Shared fabric | `ta_init.*`, `ta_queue.*`, `ta_kv.*`, `ta_runtime_cfg.*`, `ta_isr_mail.*`, `ta_sync.h` |

**Test actor:** `TA_EV_TEST_RUN` / `TA_EV_TEST_GET_DEBUG` / `TA_EV_TEST_DONE`
(`0x600` / `0x601` / `0x610`). Canonical name `test`.
PC forks `./build/test_<selector>`; device runs built-in probes (`smoke`).
HTTP form: `mode`, `selector`/`name`. Offers `TA_EV_NET_HTTP_REPLY` for the
Net gateway wait.

Run: `(cd spinme/host && make test)`.

---

## 9. As-built vs PLAN (gaps + tracking)

### Shipped (faithful in the exposition docs when marked as-built)

- Host TaskActor suite + device fabric boot (`ta_device_boot`: KvConfig,
  Draw bound queue, Net/player_http, `http` :80 listen, Scheduler,
  Controller/MPD, Log rings, test).
- Dual-stack product path demoted (`retired/uimk2_paint/`); smoke in
  `host/SMOKE.md` (`todo:3135a46a` done).
- Controller **Router** + MPDController; Draw sole glass owner; hit path
  `ta_hit_dispatch` + `ta_wire` -> ControlEvents.
- Follow glass paint: update marks dirty, bake local bitmaps, paint
  bounding-rect `push_rect` with compositing (`todo:15ee6723` done).
  XY/RLC helpers remain for host tests only.
- KV image (`ta_kv`), KvConfig actor, factory defaults, host
  `ta_boot_from_kv` / `ta_actor_init` pthread stub (`todo:afc1dc50`).
  `ta_net_kv_http_put` parses PUT; HTTP listener does not call it yet.
- Three-ring log store (`ta_log_rings`) + QuLog drain via Net on host;
  `get_debug` merges rings into HTTP blob (`ta_debug.c`).
- **Event envelope** + Python `taskevent` SoT; `ta_queue_try_*_verb`
  implemented; actors still use FIFO unless noted.

### PLAN ratified, not yet implemented (do not read as as-built)

| Gap | PLAN intent | Tracking |
|-----|-------------|----------|
| **Rotary EventRedirector** | ISR decode stays under actors; pooled time/delta always -> **Rotary** redirector, not Draw | Follow-on (not yet minted as its own todo); notes on `todo:3135a46a` |
| **MPDVolume** | Sole MVP Rotary target; Net player-state + Draw Update Screen at **50% alpha** target volume | Same; PLAN cast section |
| **Routing vs ownership** | EventRedirector routes events; Draw owns glass; **per-protocol** socket actors (Http/Ntp/QuLog/Mpd) replace monolithic Net | `todo:b946f61f` (supersedes PLAN "Net always owns TCP/IP") |
| **Net-owned NTP timesource** | Volumio `getState` has no wall ToD; Net owns SNTP via `ta_net_sntp_after_wifi` (player_http only calls that after WiFi) | `todo:15b92eaa`; device clock smoke still open |
| **Log QuLog rings + Test get_debug** | Three-ring PSRAM store; RFC-5424 TCP ACK drain; `/event/test/get_debug` | `todo:cff5c240` |
| **Richer POLL_DONE fields** | Net fills volume/playing; artist/album/song /
  seek still unused on the wire | Follow-on when getState mapping expands |
| **Coordinator rename** | Chat/PLAN "Coordinator" == as-built `MPDController` | Rename optional |
| **Fork + forever `ta.init()`** | Host `ta_actor_init` registers and loops on a thread until `ta_actor_exit`; device boot still sync `*_start()` | `todo:afc1dc50` host path shipped; device fork still open |
| **Degraded filter + selective queue take** | Process-before-emit only ordering; `peek_verb` for inform (etc.); out-of-order take = swap with front; defer non-setup msgs until setup informs land | API in `ta_queue.c`; no actor uses degraded mode yet |
| **PUT /kv on :80** | Same listener as POST `/event` | Parser only; `ta_net_http_handle_request` is POST-only |
| **Device roster boot** | `ta_boot_from_kv` after USB nucleus | Device uses fixed `ta_init_add_entry` list |
| **Logger vs Log** | PLAN single Logger policy actor | Two names: Logger queue + Log rings/drain |
| **SonosController** | Sibling route target / dialect; stub only | Deferred; non-goal of `todo:3135a46a` |
| **Delete retired paint tree** | `retired/uimk2_paint/` and optionally `uimk2/` still on disk | Needs explicit user OK to delete |

### Permanent non-goals

- Function-pointer callbacks on events: **not supported**; responses are
  events (usually to `src`; `reply_to` only for proxy).
- LVGL: out (`PLAN.md`).
- Gaussian calm path: removed; Q8 quadratic only.

## Future directions (PLAN)

Product direction lives in [`../PLAN.md`](../PLAN.md). High-signal items not
covered in the gap table:

- **UILayout vs Shape split** (display list vs generation graph) -- partial in
  host glass code; see [`shapes-and-drawing.md`](shapes-and-drawing.md).
- **EventRedirector vs resource owner:** Draw/Net stay singleton owners;
  Controller and future Rotary redirect events only.
- **Scheduler as sole timer source** posting to named actors (as-built matches
  intent; fake time on host via `ta_sched_advance_ms`).
- **1:1 FreeRTOS TaskActor tasks** on device (measure stacks before a shared
  executor).
- **Emulator tier** (QEMU / IDF linux target) after host suite is green --
  does not block current exposition fidelity work.
