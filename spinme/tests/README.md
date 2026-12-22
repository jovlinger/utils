# spinme tests

Tests live under `spinme/tests/`, grouped by subject area. Each subject
keeps Python and C apart in `py/` and `c/`.

| Subject | Python | C |
|---------|--------|---|
| `shapes/` | `shapes/py/` shape IR, emitters, packing | `shapes/c/` shape, text, viewport, UILayout |
| `draw/` | | `draw/c/` draw pipeline, RLC, under-image |
| `ui/` | `ui/py/` UI demos via `build/test_driver` | `ui/c/` glass UI, screenshots, follow chrome |
| `actors/` | | `actors/c/` actors, boot, router, wire, debug |
| `events/` | | `events/c/` envelope, queue, ISR, scheduler |
| `kv/` | | `kv/c/` KV store, actor, editor, runtime cfg |
| `net/` | | `net/c/` HTTP, MPD, SNTP, net events |
| `log/` | | `log/c/` log accept, drain, init, rings |
| `taskevent/` | `taskevent/py/` TaskEvent codecs | |
| `uimk2/` | `uimk2/py/` glyph generator | `uimk2/c/` uimk2 bench units |
| `cli/` | `cli/py/` spinmecli route | |
| `ondevice/` | Post-flash / post-OTA shell drivers for the board HTTP gateway | |

```bash
cd spinme
make test
make -C uimk2 test

cd spinme/host
# once: from utils root
../../create_pipenv.sh spinme/host
make test
../tests/ondevice/run_test.sh smoke    # after flash; needs board on LAN
```

## Python UI runners (`ui/py/`)

Product glass stack stays in C (`build/test_driver`, host-only): stdin
commands, stdout PNG paths. Pytest drives the REPL and asserts goldens /
nest probes. Title Viewport.ox is recalculated from injected `clock <ms>`
on each `update` (no move-ox action); quiet updates report `title=0`.

| Test | Teaches |
|------|---------|
| `test_xy_timed_redraw` | album 0-9 + title a-j; bit-identical vs `screenshots/xy_timed/` |
| `test_compose_timed` | title Recolor OUTSIDE(red)/INSIDE(blue), clock-driven ox |
| `test_title_clock_update` | same clock => quiet; +scroll_ms => did_title |

```bash
cd spinme/host
make build/test_driver
.venv/bin/pytest -q -c pytest.ini ../tests/ui/py
# or: make test-py
```

Interactive (human):

```bash
make test_driver
./build/test_driver --out /tmp/glass
# then: set TITLE hello / clock 80 / update / clear / paint / snap t0.png / quit
# each snap prints an absolute path on stdout
```

Refresh xy goldens: `REGEN_XY_TIMED=1 .venv/bin/pytest -q -c pytest.ini ../tests/ui/py/test_xy_timed_redraw.py`

## C units

Focused constructors and fabric tests remain C:
`test_text` / `test_viewport` / `test_shape_swap` / `test_shape_recolor`,
`test_draw_*`, `test_disi_glyphs_full`, `test_screenshots`, etc.

Shape catalog: [`../docs/shapes-and-drawing.md`](../docs/shapes-and-drawing.md).

## Pixel goldens

| Runner | What |
|--------|------|
| `ui/py/test_xy_timed_redraw.py` | product paint frames vs `screenshots/xy_timed/t00.png`..`t09.png` |
| `test_screenshots` (C, `ui/c/`) | full glass UI vs `screenshots/*.png` |

Refresh: `REGEN_XY_TIMED=1` (pytest) / `SPINME_UI_UPDATE_GOLDEN=1` (C screenshots).
