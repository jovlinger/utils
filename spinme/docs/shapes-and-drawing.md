# Shapes and drawing

As-built catalog for the glass path. Directional product intent that is not
yet code lives under **Future directions (PLAN)** at the end. Sibling
docs: [`taskactors.md`](taskactors.md) (Draw events), [`isr-and-flows.md`](isr-and-flows.md)
(hit walk), [`host-map-and-gaps.md`](host-map-and-gaps.md) (file map).

**Authority today:** C under `spinme/host/shape/` (firmware
`src/ta_host/` mirrors the same names). There is no Python SoT that emits
Shape or UILayout tables; Python owns events (`taskevent/`) and the legacy
glyph generator (`uimk2/gen_glyphs.py`).

Shape generation table: `TA_SHAPE_MAX` 1024 (`ta_uilayout.h`). Display list
cap: `TA_UILAYOUT_MAX` 64. Only UILayouts (plus chrome `ta_stack_compose`)
paint to glass. Draw is the sole glass owner (`ta_draw_glass` /
`ta_glass_paint`).

## Two tables (do not conflate)

| Table | Headers | Tags | Role |
|-------|---------|------|------|
| Generation | `ta_uilayout.h`, `ta_shape_l2r.h`, `ta_viewport.h`, `ta_shape_swap.h` | `TA_SHAPE_TAG_BITMAP` 1, `L2R` 2, `VIEWPORT` 3, `SWAP` 4 | How follow/local pixmaps are built |
| Glass write (`ta_shape_draw`) | `ta_shape_draw.h` | `TA_SD_TAG_BITMAP` 1, `COMPOSITE` 2, `XY` 3 | Scratch / RLC push path; **only XY reaches the panel** |

Product paint bakes generation shapes in phase1, then loads each exterior
into a scratch `TA_SD_TAG_XY` and pushes per-row RLC spans
(`ta_sd_xy_blit_glass` / `ta_sd_xy_push_dirty`).

## Glass path without flicker

Goal: alpha-composited bits reach the ST77916 without tearing, full-frame
flashes, or "base wiped then chrome pops in" frames.

**No full-frame SRAM double buffer.** A 360x360 RGB565 pair is ~518 KB and
was rejected. The panel path is **partial updates** through a small **QSPI
DMA staging band** in internal/`MALLOC_CAP_DMA` SRAM. PSRAM holds shape
pixmaps; peripherals cannot DMA from PSRAM, so every push copies through
that band.

**Pipeline (`ta_glass_paint`), ordered so the user never sees a half frame:**

1. **`ta_draw_update`** -- set dirty flags / defs only. Never rewrites
   `*pixels`. Clock digit packs may change here without touching glass.
2. **`ta_draw_phase1`** -- farthest -> nearest, rebuild dirty **local**
   pixmaps only. Text paper is transparent: each dirty L2R/Viewport
   composites the matching crop of the base (artwork) under glyphs
   (`base_shape_idx`). There is no panel-sized shadow bitmap. Viewports
   blit at `-ox` and again at `period - ox` for wrap.
3. **`ta_draw_phase2`** -- nearest -> farthest coverage cull; emit the
   exterior push list; clear dirty bits.
4. **Execute pushes farthest-first** so a farther rect never overwrites a
   nearer one already on glass.
5. **TRANSPORT / NAV** never push a base-only wipe. `ta_stack_compose`
   builds one scratch: base crop + follow text under the icon + icon with
   pack66 `over`, then one XY/RLC push of that exterior.
6. **Non-zero SwapShape page** short-circuits follow chrome: one full-panel
   push of the active child bitmap (`g.swap.active != 0`).

**Alpha:** pack66 `A2` -- 0 skip, 1..2 blend, 3 opaque. `over` runs in the
local pixmap or compose scratch **before** the band sees bytes, so the
panel gets already-resolved RGB (device path still pack66 until the
driver expands). Pending vs settled chrome uses a2=1 vs a2=2 so track text
shows through strokes without a second full-panel pass.

**Dirty policy:** a dirty base dirties everything above it (z+). Unchanged
cadence updates that do not mark dirty do not push. Idle backlight-off
skips paints entirely; wake marks all dirty once and repaints.

**Locking:** do not hold the shape lock across a stalling QSPI TX; snapshot
into the SRAM band (or finish the span) then release. ISR never paints.

**Host checks:** `test_draw_glass_contract`, `test_draw_glass_owner`,
`test_under_image`, `test_xy_timed_redraw` (bit-identical RLC path),
`test_screenshots` (pixel RGB goldens).

### Generation tags (as-built)

| Tag | Value | Struct | Role |
|-----|-------|--------|------|
| `TA_SHAPE_TAG_BITMAP` | 1 | `ta_shape_bitmap_t` | Fixed pack66 pixmap (`w`,`h`,`*pixels`) |
| `TA_SHAPE_TAG_L2R` | 2 | `ta_shape_l2r_t` | Left-to-right composite of child bitmaps via shapepack |
| `TA_SHAPE_TAG_VIEWPORT` | 3 | `ta_shape_viewport_t` | Window over a child; `ox`/`oy` scroll |
| `TA_SHAPE_TAG_SWAP` | 4 | `ta_shape_swap_t` | N same-size children (`TA_SWAP_MAX` 8); show exactly one `active` |

Under-image / album art is a **BitMap** used as the panel base, not a fifth
tag. **Text is not a Shape:** `ta_text_build` is a constructor (ASCII +
glyph map + kerning -> L2R pack); callers then point a UILayout at that L2R.

### pack66 pixel word

```text
bits  0..5   R6
bits  8..13  G6
bits 16..21  B6
bits 24..25  A2   (0 with RGB=0 = hole, 1..2 blend, 3 opaque)
```

Hole constant: `TA_PACK66_TRANSPARENT` (`0`). Nonzero RGB with a2==0 is
**clamped additive**, not a hole -- glyph clear texels must use the constant.

Pseudo:

```
pack66(r,g,b,a) = (r&63) | (g&63)<<8 | (b&63)<<16 | (a&3)<<24
over(dst, src):
  if src == TA_PACK66_TRANSPARENT: return dst
  if src.a == 0: return additive(dst, src)   # not a hole
  if src.a >= 3: return src
  return pack66( (src.rgb*src.a + dst.rgb*(3-src.a))/3 , a=3 )
```

### UILayout word (display list entry, not a Shape)

One `uint32_t` (`ta_uilayout_t`). APIs: `ta_uilo_make` / `ta_uilo_dirty` /
`ta_uilo_x` / `ta_uilo_y` / `ta_uilo_shape` / `ta_uilo_set_dirty`.

```text
bit 0        dirty
bit 1        pad          (reserved; do not steal for accept_hit)
bits 2..11   x   (int10, 0..1023)
bits 12..21  y   (int10)
bits 22..31  shape idx (idx10, 0..1023)
```

`accept_hit[]`, `paint_once[]`, and `fn_enum[]` are parallel `uint8_t`
arrays on `ta_follow_chrome_t` (not packed into the word).

**Example:** dirty volume line at (20, 280) pointing at shape idx 5:

```
ta_uilo_make(1, 20, 280, 5)
# == 0x01518051
# shape=5 << 22 | y=280 << 12 | x=20 << 2 | dirty=1
```

### Shapepack index packing (ShapeL2R `pack[]`)

Each pack word is a `uint32_t`. The **top 2 bits are the density tag**; the
**remaining 30 bits** hold tightly packed child shape idxs (low bits first).
Idx `0` is the stream terminator (`TA_SHAPEPACK_END`).

| Tag enum | Top2 | Name | Idx width | Max idxs / word | Idx bits used |
|----------|------|------|-----------|-----------------|---------------|
| `TA_PACK_TAG_6x5` | `00` | six x 5-bit | 5 | 6 | 30 (bits 0..29) |
| `TA_PACK_TAG_5x6` | `01` | five x 6-bit | 6 | 5 | 30 |
| `TA_PACK_TAG_4x7` | `10` | four x 7-bit | 7 | 4 | 28 (bits 0..27) |
| `TA_PACK_TAG_3x10` | `11` | three x 10-bit | 10 | 3 | 30 |

**6x5 explicit layout** (densest; glyph runs often use this when idxs < 32):

```text
uint32_t word:
  bits 31..30  tag = 00  (TA_PACK_TAG_6x5)
  bits 29..25  idx5   (6th child, slot 5)
  bits 24..20  idx4
  bits 19..15  idx3
  bits 14..10  idx2
  bits  9..5   idx1
  bits  4..0   idx0   (1st child, slot 0)
```

Encode / decode: `ta_shapepack_encode` / `ta_shapepack_decode_word`.
Terminator word is tag in the top bits with all idx fields zero.

### Pseudo: each generation shape kind

**BitMap**

```
bake(bitmap):  # already has pixels; phase1 no-op
paint(dst, ox, oy, bitmap):
  for each pixel p in bitmap:
    if p.a != 0: dst[ox+x,oy+y] = over(dst[...], p)
```

**ShapeL2R**

```
bake(l2r):
  clear l2r.pixels
  x = 0
  for idx in unpack(l2r.pack):           # stop at idx 0
    child = shape_table[idx]             # BitMap glyph etc.
    blit child at (x, 0) into l2r.pixels
    x += child.w + kerning_for_item
  l2r.w, l2r.h = computed size
```

**Viewport**

```
bake(vp):
  clear vp.pixels
  blit_base_crop into vp.pixels at window (ex,ey)   # optional under
  child = shape_table[vp.child_idx]
  blit child at (-vp.ox, -vp.oy) into vp.pixels
  if child.w > vp.w: also blit wrapped copy at period - ox
```

**SwapShape**

```
bind(swap):
  require all children same w/h and non-null pixels
  swap.pixels = alias of children[swap.active].pixels
set_active(i):
  swap.active = i; dirty; bind again
paint: same as BitMap using aliased pixels
```

### Chrome icon bitmaps (play / pause / arrows)

These are ordinary **BitMap** shapes filled by `ta_chrome_icons_*`, then
shown through follow slots TRANSPORT and NAV.

| Glyph | API | Size | Geometry | a2 |
|-------|-----|------|----------|-----|
| Play | `ta_chrome_icon_play_outline` | 90x90 (`TA_CHROME_ICON_PX`) | Three thick strokes: left vertical + two diagonals to a tip (hollow triangle outline) | body_a2 from caller |
| Pause (stop bars) | `ta_chrome_icon_pause_outline` | 90x90 | Two vertical rounded bars (outline strokes) | body_a2 from caller |
| Up arrow | `ta_chrome_icon_up_solid` | 60x60 (`TA_CHROME_NAV_PX`) | Filled triangle head + stem | always opaque a2=3 |
| Down arrow | `ta_chrome_icon_down_solid` | 60x60 | Filled triangle head + stem | always opaque a2=3 |

**Play / pause (center transport)**

- Placement: panel center (`(panel - 90)/2`).
- Meaning: tap toggles play/pause (`TA_FN_TRANSPORT_TOGGLE`).
- Desired glyph leads; ink a2 tracks poll agreement:
  - `a2=1` (`TA_CHROME_A2_PENDING`) while `playing != playing_polled`
  - `a2=2` (`TA_CHROME_A2_SETTLED`) when they agree (still translucent so
    track text shows through the strokes)
- Paint path: `ta_stack_compose_exterior` = base crop + follow text layers
  under TRANSPORT + icon, then one resolved push (never base-only wipe).

**Up / down (12 o'clock nav)**

- Placement: top center (`button_y`), **above** the SwapShape page content.
- Same hit box; glyph flips with mode:
  - **Selected**: solid **up** = enter choosing / back-out affordance
  - **Selecting**: solid **down** = commit the previewed Swap child
- Wired as `TA_FN_NAV` (not owned by SwapShape itself).

### Follow chrome slots

`TA_FOLLOW_N` is **10**. Built by `ta_follow_chrome_build` /
`ta_follow_chrome_place` (`ta_follow_chrome.c`).

| Slot | Index | Hit? | Dynamic high-z? | Shape role |
|------|-------|------|-----------------|------------|
| BASE | 0 | no | no (paint-once) | BitMap album / disintegration |
| ZONE | 1 | no | no | L2R text |
| ARTIST | 2 | no | no | L2R text |
| ALBUM | 3 | no | no | L2R text |
| TITLE | 4 | no | yes (scroll) | Viewport over TITLE L2R; y centered on transport |
| VOLUME | 5 | yes | no | L2R text (`TA_FN_VOLUME`) |
| TRANSPORT | 6 | yes | no | BitMap play/pause 90px |
| CLOCK | 7 | no | yes | L2R text |
| NAV | 8 | yes | no | BitMap up/down 60px |
| DEBUG | 9 | yes | no | debug capture (`TA_FN_DEBUG`), 6 o'clock |

High-z dynamic (not paint-once): TITLE and CLOCK only
(`ta_follow_is_high_z_dynamic`).

**Place metrics example** (360 panel, text column + centered chrome):

```
ta_follow_metrics_t m = {
  .panel_w = 360, .panel_h = 360,
  .text_x = 20, .text_y = 40, .text_h = 24, .gap = 6,
  .button_y = 12,
  .transport_w = 90, .transport_h = 90,
  .nav_w = 60, .nav_h = 60,
  .debug_w = 60, .debug_h = 60,
};
ta_follow_chrome_place(&chrome, &m);
```

### SwapShape modes

| Mode | Meaning |
|------|---------|
| Selected | Committed child (e.g. MPD follow page). No chooser ring. |
| Selecting | Overlay on; rotary steps `active`; down-arrow commits. |

Shapes do not hold function pointers. Interactive slots carry `fn_enum`;
`ta_wire_touch` / `ta_wire_rotary` switch on it.

### XYShape-only glass write (`ta_shape_draw`)

Only `TA_SD_TAG_XY` reaches the glass. Each XY owns a pixmap plus per-row RLC
dirty (`rlc_n` words per row, default `TA_SD_RLC_N` 2; `/2` units). `rlc_n`
lives on the shape as layout metadata (not packed into `w`/`h`). Rebuild
from child -> mark-full or derive RLC -> `ta_sd_xy_blit_glass` /
`ta_sd_xy_push_dirty`. Those paint paths sample TeX-style **badness** on
the shape as **mean per raster line** (float): overflow = transparent
pixels inside combined RLC / `h`; slack = unused range slots / `h`. Running
mean across paints; `ta_sd_format_badness_report` / Draw `debug_status`
surface them. Host `test_xy_timed_redraw` paints 0-9 / a-j solely through
that path. Product `ta_glass_paint` bakes via phase1/phase2, then loads
each exterior into a scratch XY and pushes RLC spans.

Locked asset band: indices `1..TA_SD_LOCKED_MAX` (127) are never GC'd into.

### Pseudo: whole UI paint (follow page)

```
glass_paint():
  if !lit: return 0
  if swap.active != 0:
    glass_push_xy(full panel of active swap child); return

  phase1(scene):                     # bake dirty L2R / Viewport / Swap bind
  pushes = phase2(scene)             # nearest-first dirty exteriors
  for push in reverse(pushes):       # farthest first on glass
    hdr = shape_table[push.shape]
    if hdr is TRANSPORT or NAV:
      composed = stack_compose(
        base_crop(exterior),
        blit each follow slot below top_slot,
        blit hdr icon at (0,0) with a2)
      glass_push_xy(exterior, composed)   # scratch XY + RLC spans
    else:
      glass_push_xy(exterior, hdr.pixels)

stack_compose(dst, ex, ey, ...):
  blit base into dst
  for slot in 0 .. top_slot-1:
    blit shape_table[uilo[slot]] at (uilo.x-ex, uilo.y-ey)
  blit top icon with pack66 over
```

### Host demo graphics (before ESP)

Pixel-perfect goldens live under `spinme/screenshots/`. See
[`../screenshots/README.md`](../screenshots/README.md).

```bash
cd spinme/host
make build/test_screenshots && ./build/test_screenshots
# after intentional UI change:
SPINME_UI_UPDATE_GOLDEN=1 ./build/test_screenshots

make build/test_xy_timed_redraw && ./build/test_xy_timed_redraw
REGEN_XY_TIMED=1 ./build/test_xy_timed_redraw
```

`test_screenshots` loads device `glyphs.bin` + `disintegration_360.rgba`,
paints 360 glass into `build/ui_actual/`, and compares RGB to goldens
(`main_mpd`, `main_playing`, `selecting_overlay`, `kv_view`, `kv_edit`).

### Host unit tests (shape / glass)

Live under `spinme/host/tests/local/`. Full suite: `(cd spinme/host && make test)`.
Broader inventory: [`../host/tests/README.md`](../host/tests/README.md).

| File | Contract |
|------|----------|
| `test_uilayout.c` | UILayout 32-bit dirty/x/y/shape word; pack66 BitMap in the shape table |
| `test_shape_l2r.c` | Shapepack tag densities (6x5..3x10) and L2R width/height from children |
| `test_shape_swap.c` | SwapShape binds n equal-size children and shows exactly one active |
| `test_shape_draw.c` | SD tagged union + XY RLC glass helpers |
| `test_text.c` | `ta_text_build` ASCII+glyph map -> ShapeL2R pack+kern stream |
| `test_viewport.c` | Viewport ox scroll bakes child window; under-image buffer stays intact |
| `test_follow_chrome.c` | Follow chrome: ten UILayout slots, paint-once vs high-z title/clock |
| `test_draw_update.c` | update marks defs/dirty and shadow-propagates without rewriting pixels |
| `test_draw_phase1.c` | phase1 bakes dirty L2R/viewport farthest-to-nearest (no LCD push) |
| `test_draw_phase2.c` | phase2 emits whole dirty exteriors, culls covered ones, clears dirty |
| `test_draw_glass_contract.c` | Glass pipeline: update + phase1 + phase2 + under-image together |
| `test_draw_glass_owner.c` | End-to-end: Draw owns glass -- ISR hit, MPD/Net status, paint pushes |
| `test_under_image.c` | Dirty base invalidates covering exteriors that must redraw |
| `test_hit_dispatch.c` | Hit walk on accept_hit slots posts ControlEvents through Router |
| `test_wire.c` | fn_enum wire: nav select and swap step without function pointers on shapes |
| `test_artwork.c` | Calm Q8 upscale to pack66, skip default art, oneshot album change |
| `test_screenshots.c` | Pixel-perfect glass UI vs PNG goldens |
| `test_xy_timed_redraw.c` | Bit-identical RLC XY path vs `screenshots/xy_timed/` |

## Future directions (PLAN)

From [`../PLAN.md`](../PLAN.md). These are **not** as-built unless noted.

| Topic | PLAN intent | Status vs code |
|-------|-------------|----------------|
| UILayout vs Shape split | Display list vs generation graph | **As-built** (this doc) |
| No panel-sized glass shadow | Per-Shape local pixmaps only | **As-built** |
| Viewport scroll | ox/oy on Viewport; UILayout exterior sealed | **As-built** (title) |
| Text constructor | ASCII -> L2R; not a Shape tag | **As-built** (`ta_text`) |
| Static shadow / lower dirties higher | Naive = all z+ today | **Partial**; intersect-only invalidation still PLAN |
| Under-Cache Shape | Explicit sealed under-image Cache for scroll over base | **Partial** via under-image policy; named Cache Shape not a fifth tag |
| Volume target at 50% alpha | Rotary -> MPDVolume -> Draw Update Screen while Net set in flight | **PLAN** (`host-map-and-gaps`); transport a2 pending/settled is as-built for play glyph only |
| Hit opacity sampling | Optional inside hit walk (pad bit reserved) | **PLAN**; accept_hit is parallel flags only |
| Intersect damage cull | Invalidate only z+ exteriors that intersect dirty rect | **PLAN** (less naive policy) |
| HW 2D accel seam | ESP32-P4 PPA fill/blend/SRM under Draw without pack66 rewrite | Research ticket `todo:1fbcad87` (groom); not in host yet |
| Delete retired paint | Drop `retired/uimk2_paint/` / optionally `uimk2/` | Needs explicit delete OK |

Permanent non-goals (PLAN + host-map): LVGL; Gaussian calm (Q8 only);
function pointers on shapes or events.
