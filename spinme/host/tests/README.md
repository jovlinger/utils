# Host tests layout

| Dir | Runs where | Contents |
|-----|------------|----------|
| `local/` | Build machine | All PC unit + golden tests (`make test`) |
| `ondevice/` | Build machine -> board | Post-flash / post-OTA via HTTP event gateway |

```bash
cd spinme/host && make test
./tests/ondevice/run_test.sh smoke    # after flash; needs board on LAN
```

## local/ layout-engine demos

These tests double as worked examples (read the file header first):

| Binary | Teaches |
|--------|---------|
| `test_compose_timed` | Product glass only: title Recolor OUTSIDE(red)/INSIDE(blue), scroll, transport/album; `build/compose_timed/` |
| `test_xy_timed_redraw` | Product glass only: timed album digit 0-9 + title letter a-j under soft transport; `screenshots/xy_timed/` |
| `test_text` / `test_viewport` / `test_shape_swap` / `test_shape_recolor` | Focused constructors for the pieces above |
| `test_disi_glyphs_full` | Follow glass meta T2B album line; glyph top vs bottom color |

```bash
cd spinme/host
make build/test_compose_timed && ./build/test_compose_timed
```

Shape catalog: [`../../docs/shapes-and-drawing.md`](../../docs/shapes-and-drawing.md).

## local/ pixel goldens (examples)

| Binary | What |
|--------|------|
| `test_xy_timed_redraw` | Product `ta_glass_paint`: album 0-9, title a-j, soft transport; bit-identical PNG vs `screenshots/xy_timed/t00.png`..`t09.png` |
| `test_screenshots` | Full glass UI; pixel RGB equal vs `screenshots/*.png` |

Refresh: `REGEN_XY_TIMED=1` / `SPINME_UI_UPDATE_GOLDEN=1` (cwd `spinme/host`).
