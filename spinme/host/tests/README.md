# Host tests layout

| Dir | Runs where | Contents |
|-----|------------|----------|
| `local/` | Build machine | PC C unit tests (`make test` C half) |
| `ui/` | Build machine | UI layout demos via Python + `build/test_driver` |
| `ondevice/` | Build machine -> board | Post-flash / post-OTA via HTTP event gateway |

```bash
cd spinme/host
# once: from utils root
../../create_pipenv.sh spinme/host
make test
./tests/ondevice/run_test.sh smoke    # after flash; needs board on LAN
```

## Python UI runners (`tests/ui/`)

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
.venv/bin/pytest -q tests/ui
# or: make test-py
```

Interactive (human):

```bash
make test_driver
./build/test_driver --out /tmp/glass
# then: set TITLE hello / clock 80 / update / clear / paint / snap t0.png / quit
# each snap prints an absolute path on stdout
```

Refresh xy goldens: `REGEN_XY_TIMED=1 .venv/bin/pytest -q tests/ui/test_xy_timed_redraw.py`

## local/ C units (still CHECK binaries)

Focused constructors and fabric tests remain C:
`test_text` / `test_viewport` / `test_shape_swap` / `test_shape_recolor`,
`test_draw_*`, `test_disi_glyphs_full`, `test_screenshots`, etc.

Shape catalog: [`../../docs/shapes-and-drawing.md`](../../docs/shapes-and-drawing.md).

## local/ pixel goldens

| Runner | What |
|--------|------|
| `tests/ui/test_xy_timed_redraw.py` | product paint frames vs `screenshots/xy_timed/t00.png`..`t09.png` |
| `test_screenshots` (C) | full glass UI vs `screenshots/*.png` |

Refresh: `REGEN_XY_TIMED=1` (pytest) / `SPINME_UI_UPDATE_GOLDEN=1` (C screenshots).
