# Shapes and drawing

As-built catalog for the glass path. The **target paint assembly** (update /
dirty / paint phases, including "only XYShapes reach the screen") lives under
**Target paint assembly** in Future directions -- that org is the design
contract; the sections below are what ships today. Sibling docs:
[`taskactors.md`](taskactors.md) (Draw events), [`isr-and-flows.md`](isr-and-flows.md)
(hit walk), [`host-map-and-gaps.md`](host-map-and-gaps.md) (file map).

**Authority today (live product):** C under `spinme/host/shape/` (firmware
`src/ta_host/` mirrors the same names) via `DRAW_CORE`. Python IR under
`spinme/shapes/` emits isomorphic C into `shapes/generated/`, linked into
host `DRAW_CORE`; `ta_glass_paint` calls `ta_ir_glass_paint` (ContentShape
2a + XYShape 2b + clear). IR 2b is a stub: panel pixels still come from
phase1/phase2. `ir_shapes` remains a compile/smoke binary. Firmware
`ta_host` static-links the same IR units (`todo:7a76d309` objid:005e; USB
nucleus). Events SoT remains `taskevent/`.

Shape generation table: `TA_SHAPE_MAX` 1024 (`ta_uilayout.h`). Display list
cap: `TA_UILAYOUT_MAX` 64. **As-built:** UILayouts (plus chrome
`ta_stack_compose`) push exteriors to glass -- not an XYShape-only screen
list. Draw is the sole glass owner (`ta_draw_glass` / `ta_glass_paint`).

## Two tables (do not conflate)

| Table | Headers | Tags | Role |
|-------|---------|------|------|
| Generation | `ta_uilayout.h`, `ta_shape_l2r.h`, `ta_viewport.h`, `ta_shape_swap.h` | `TA_SHAPE_TAG_BITMAP` 1, `L2R` 2, `VIEWPORT` 3, `SWAP` 4 | How follow/local pixmaps are built |
| Glass write (`ta_shape_draw`) | `ta_shape_draw.h` | `TA_SD_TAG_BITMAP` 1, `COMPOSITE` 2, `XY` 3 | Optional XY/RLC helpers for tests; **follow paint does not use them** |

Product paint bakes generation shapes in phase1, then
`glass_push_xy` calls `backend->push_rect` once per dirty **bounding
exterior** (already composited pixels + stride).

## Glass path without flicker (as-built)

Goal: alpha-composited bits reach the ST77916 without tearing, full-frame
flashes, or "base wiped then chrome pops in" frames. For the target
update / dirty / paint org, see Future directions -- Target paint assembly.

**No full-frame SRAM double buffer.** A 360x360 RGB565 pair is ~518 KB and
was rejected. The panel path is **partial updates** through a small **QSPI
DMA staging band** in internal/`MALLOC_CAP_DMA` SRAM. PSRAM holds shape
pixmaps; peripherals cannot DMA from PSRAM, so every push copies through
that band.

**Pipeline (`ta_glass_paint`), ordered so the user never sees a half frame:**

1. **`ta_draw_update` (library walker)** + **`ta_ws_update_node` (app)** --
   defs + dirty only; never rewrites `*pixels`. Library walks nodes;
   Waveshare `switch (update_enum)` owns clock represent and title scroll.
2. **`ta_draw_phase1`** -- farthest -> nearest, rebuild dirty **local**
   pixmaps only. Text paper is transparent: each dirty L2R/Viewport
   composites the matching crop of the base (artwork) under glyphs
   (`base_shape_idx`). There is no panel-sized shadow bitmap. Viewports
   blit at `-ox` and again at `period - ox` for wrap.
3. **`ta_draw_phase2`** -- nearest -> farthest coverage cull; emit the
   exterior push list; clear dirty bits.
4. **Execute pushes farthest-first** so a farther rect never overwrites a
   nearer one already on glass.
5. **TRANSPORT / NAV / TITLE** never push a base-only wipe over farther
   follow ink. `ta_stack_compose` builds one scratch: base crop + follow
   layers under the exterior + top shape with pack66 `over`, then one
   bounding-rect `push_rect`. TITLE bakes on transparent paper
   (`viewport_no_base`) because it sits on the transport band and overlaps
   META album/artist.
6. **Non-zero SwapShape page** short-circuits follow chrome: one full-panel
   push of the active child bitmap (`g.swap.active != 0`).

**Alpha:** one blend for all pixmaps. Exactly one hole:
`TRANSPARENT` = RGB 0,0,0 and a2=0. Nonzero RGB with a2=0 is clamped
additive (not used by glyphs). a2 **1 / 2 / 3** = **25% / 50% / 100%**
src-over (glyph AA, chrome, shapes). Album art is a2=3. Soft a2 must not
resolve against transparent paper (black fringes). `over` runs in the local
pixmap or compose scratch before the band sees bytes. Pending vs settled
chrome uses a2=1 vs a2=2 so track text shows through strokes.

**Dirty policy:** a dirty base dirties everything above it (z+). Unchanged
cadence updates that do not mark dirty do not push. Idle backlight-off
skips paints entirely; wake marks all dirty once and repaints.

**Locking:** do not hold the shape lock across a stalling QSPI TX; snapshot
into the SRAM band (or finish the span) then release. ISR never paints.

**Host checks:** `test_draw_glass_contract`, `test_draw_glass_owner`,
`test_under_image`, `tests/ui` pytest + `build/test_driver` (product timed paint
goldens / compose nests; stdin commands, stdout PNG paths; title ox from
`clock` ms + `update`), `test_screenshots` (pixel RGB goldens, still a C CHECK
binary).

### Generation tags (as-built)

| Tag | Value | Struct | Role |
|-----|-------|--------|------|
| `TA_SHAPE_TAG_BITMAP` | 1 | `ta_shape_bitmap_t` | Fixed pack66 pixmap (`w`,`h`,`*pixels`) |
| `TA_SHAPE_TAG_L2R` | 2 | `ta_shape_l2r_t` | Left-to-right composite of child bitmaps via shapepack |
| `TA_SHAPE_TAG_VIEWPORT` | 3 | `ta_shape_viewport_t` | Window over a child; `ox`/`oy` scroll |
| `TA_SHAPE_TAG_SWAP` | 4 | `ta_shape_swap_t` | N same-size children (`TA_SWAP_MAX` 8); show exactly one `active` |
| `TA_SHAPE_TAG_T2B` | 5 | `ta_shape_t2b_t` | Top-to-bottom stack; LEFT/CENTER/RIGHT justify; optional circle-edge radius |
| `TA_SHAPE_TAG_RECOLOR` | 6 | `ta_shape_recolor_t` | Wrap a child; remap exact from RGB -> to RGB; keep a2 |

Under-image / album art is a **BitMap** used as the panel base. **Text is not
a Shape:** `ta_text_build` builds an L2R; the follow meta column packs
zone/artist/album L2Rs into a **T2B** (`TA_T2B_JUSTIFY_LEFT`, radius =
panel/2) so each line's top-left sits on the round glass chord. CENTER
ignores radius; LEFT/RIGHT with radius>0 do not clip the opposite edge.
**Product:** ZONE UILayout points at `TA_GLASS_IDX_META_T2B`; ARTIST/ALBUM
follow slots are empty holes.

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

### Bake vs paint (definitions)

These names are the mental model for as-built C (`ta_draw_update`,
`ta_draw_phase1`, glass push / `ta_draw_blit_bitmap`). Illustrative Python
below matches the structs and switches; it is not a shipped interpreter.

| Verb | When | Touches `*pixels`? | Job |
|------|------|--------------------|-----|
| **update** (defs) | Scheduler / `ta_glass_update` cadence | **No** | Enum-dispatch per scene node; rewrite Shape **fields** (pack idxs, ox, active, ...) and set `Shape.dirty` + matching `UILayout.dirty` + static shadow |
| **bake** (phase1) | Start of `ta_glass_paint`, farthest -> nearest | **Yes** (local pixmap only) | Tag-dispatch on dirty generation shapes; rebuild that shape's local bitmap `pixels` (or Swap alias). Never talks to QSPI |
| **paint** (glass push) | After phase2 exteriors | Compose dst only (TRANSPORT/NAV) | **Bounding-rect** `push_rect`: whole dirty UILayout exterior, z-order, pack66 compositing, one rect per exterior |

**Product contract (as-built):** update marks dirty; bake draws the local
bitmap; paint does bounding-rect redraw with compositing. Damage choice is
whole shape-rects in z order (not global panel, not granular bands). Once
the dirty exterior set is known, repair does not need former pixel values
(full z redraw into that clip; cached layers ignored for now).

BitMap usually skips bake (pixels already owned). Swap bake is `bind`
(alias), not a pixel fill. Per-row RLC / `derive_rlc` remain in
`ta_shape_draw` for host tests only; follow glass no longer allocates a
scratch XY or calls `mark_full`.

### Full generation shape definitions (Python)

```python
from __future__ import annotations
from dataclasses import dataclass, field
from enum import IntEnum
from typing import List, Optional, Sequence, Union

# pack66 word: R6 | G6<<8 | B6<<16 | A2<<24
Pack66 = int
TA_PACK66_TRANSPARENT = 0
TA_SHAPE_MAX = 1024
TA_SWAP_MAX = 8
TA_PHASE1_SCROLL_GAP = 24  # px between scroll child and wrap copy
TA_SHAPEPACK_END = 0


class ShapeTag(IntEnum):
    BITMAP = 1
    L2R = 2
    VIEWPORT = 3
    SWAP = 4


class PackTag(IntEnum):
    x6_5 = 0  # six x 5-bit idxs
    x5_6 = 1
    x4_7 = 2
    x3_10 = 3


class UpdateEnum(IntEnum):
    NOOP = 0
    REPRESENT_TIME = 1  # clock L2R: rewrite pack from HH:MM:SS glyphs


@dataclass
class ShapeBitMap:
    tag: ShapeTag = ShapeTag.BITMAP
    dirty: int = 0
    w: int = 0
    h: int = 0
    pixels: Optional[List[Pack66]] = None  # len == w*h; caller-owned


@dataclass
class ShapeL2R:
    tag: ShapeTag = ShapeTag.L2R
    dirty: int = 0
    w: int = 0
    h: int = 0
    pixels: Optional[List[Pack66]] = None  # bake target; may be None until phase1
    pack: List[int] = field(default_factory=list)  # shapepack words
    kernings: Optional[List[int]] = None  # signed per item; may be None
    n_items: int = 0  # unpacked count excl terminator


@dataclass
class ShapeViewport:
    tag: ShapeTag = ShapeTag.VIEWPORT
    dirty: int = 0
    w: int = 0  # window
    h: int = 0
    pixels: Optional[List[Pack66]] = None  # window-sized bake target
    child_idx: int = 0  # BitMap or L2R content
    ox: int = 0
    oy: int = 0


@dataclass
class ShapeSwap:
    tag: ShapeTag = ShapeTag.SWAP
    dirty: int = 0
    w: int = 0
    h: int = 0
    pixels: Optional[List[Pack66]] = None  # alias of active child after bind
    n: int = 0
    active: int = 0
    child_idx: List[int] = field(default_factory=list)  # len <= TA_SWAP_MAX


Shape = Union[ShapeBitMap, ShapeL2R, ShapeViewport, ShapeSwap]

# Display-list word fields (packed uint32 in C).
@dataclass
class UILayout:
    dirty: int
    x: int
    y: int
    shape: int  # idx into shape_table


@dataclass
class DrawNode:
    shape_idx: int
    update_enum: UpdateEnum
    shadow_higher: Sequence[int] = ()  # static z+ idxs dirtied with this


@dataclass
class DrawScene:
    uilo: List[UILayout]
    nodes: List[DrawNode]
    digit_glyph: List[int]  # idxs for '0'..'9'
    colon_glyph: int  # 0 => fall back to digit_glyph[0]
    clock_hhmmss: str  # "HH:MM:SS"
    shape_table: List[Optional[Shape]]  # idx 0 unused / None sentinel


@dataclass
class Phase1Opts:
    under_shape_idx: int = 0  # legacy under-Cache BitMap (0 = none)
    base_shape_idx: int = 0   # albumart / boot BitMap (0 = none)
    base_x: int = 0
    base_y: int = 0
```

### Update: redefine only (no bake, no paint)

`ta_draw_update` walks `scene.nodes` and switches on **`update_enum`**, not on
Shape tag. As-built enums: `NOOP`, `REPRESENT_TIME` (follow CLOCK node).
It may rewrite L2R pack/kern/size metadata and set dirty bits; it must leave
`pixels` bytes alone (pointer may be preserved).

```python
def mark_dirty(scene: DrawScene, shape_idx: int) -> None:
    hdr = scene.shape_table[shape_idx]
    if hdr is not None:
        hdr.dirty = 1
    for i, u in enumerate(scene.uilo):
        if u.shape == shape_idx:
            scene.uilo[i] = UILayout(1, u.x, u.y, u.shape)


def propagate_shadow(scene: DrawScene, node: DrawNode) -> None:
    for higher in node.shadow_higher:
        mark_dirty(scene, higher)


def update_represent_time(scene: DrawScene, node: DrawNode) -> None:
    """Clock: map HH:MM:SS chars -> glyph BitMap idxs; repack L2R defs only."""
    l2r = scene.shape_table[node.shape_idx]
    assert isinstance(l2r, ShapeL2R)
    idxs: List[int] = []
    for ch in scene.clock_hhmmss:
        if "0" <= ch <= "9":
            idxs.append(scene.digit_glyph[ord(ch) - ord("0")])
        elif ch == ":":
            g = scene.colon_glyph or scene.digit_glyph[0]
            idxs.append(g)
        else:
            raise ValueError(ch)
    keep_px = l2r.pixels
    l2r.pack = shapepack_encode(idxs, PackTag.x4_7)  # C: ta_shapepack_encode
    l2r.n_items = len(idxs)
    l2r.kernings = None
    l2r.w, l2r.h = l2r_compute_size(l2r, scene.shape_table)
    l2r.pixels = keep_px  # defs only -- pixmap bytes untouched
    mark_dirty(scene, node.shape_idx)
    propagate_shadow(scene, node)


def draw_update(scene: DrawScene) -> None:
    """C: ta_draw_update -- generation *policy* switch, not tag switch."""
    for node in scene.nodes:
        if node.update_enum == UpdateEnum.NOOP:
            continue
        if node.update_enum == UpdateEnum.REPRESENT_TIME:
            update_represent_time(scene, node)
        else:
            raise ValueError(node.update_enum)
```

Cadence example (`ta_glass_update`): once per second, if `clock_hhmmss`
changed, copy the new string into the scene and call `draw_update`. Follow
install sets `nodes[CLOCK].update_enum = REPRESENT_TIME` and every other
slot `NOOP`. Title scroll changes `Viewport.ox` elsewhere (Scheduler), then
marks dirty -- that is still **update/defs**, not bake.

### Bake: tag switch materializes local pixels (phase1)

`ta_draw_phase1` walks UILayouts farthest -> nearest. For each **dirty**
shape it switches on **`hdr.tag`**. It does not clear dirty (phase2 does).

```python
def blit_bitmap(
    dst: List[Pack66], dst_w: int, dst_h: int, ox: int, oy: int, src: ShapeBitMap
) -> None:
    """pack66 over into dst; C: ta_draw_blit_bitmap / ta_sd_blend."""
    assert src.pixels is not None
    for y in range(src.h):
        dy = oy + y
        if dy < 0 or dy >= dst_h:
            continue
        for x in range(src.w):
            dx = ox + x
            if dx < 0 or dx >= dst_w:
                continue
            di = dy * dst_w + dx
            dst[di] = pack66_over(dst[di], src.pixels[y * src.w + x])


def blit_base_crop(
    dst: List[Pack66],
    w: int,
    h: int,
    ex: int,
    ey: int,
    base: Optional[ShapeBitMap],
    base_x: int,
    base_y: int,
) -> None:
    if base is None or base.pixels is None:
        return
    for y in range(h):
        sy = ey + y - base_y
        if sy < 0 or sy >= base.h:
            continue
        for x in range(w):
            sx = ex + x - base_x
            if 0 <= sx < base.w:
                dst[y * w + x] = base.pixels[sy * base.w + sx]


def bake_l2r(
    l2r: ShapeL2R,
    under: Optional[ShapeBitMap],
    ex: int,
    ey: int,
    base: Optional[ShapeBitMap],
    base_x: int,
    base_y: int,
    shape_table: Sequence[Optional[Shape]],
) -> None:
    assert l2r.pixels is not None and l2r.w and l2r.h
    for i in range(l2r.w * l2r.h):
        l2r.pixels[i] = TA_PACK66_TRANSPARENT
    blit_base_crop(l2r.pixels, l2r.w, l2r.h, ex, ey, base, base_x, base_y)
    if under is not None:
        blit_bitmap(l2r.pixels, l2r.w, l2r.h, 0, 0, under)
    ox = 0
    item = 0
    shapepack_foldl(l2r.pack, visit_child, None)  # packed list stays packed; stops when the last index in the word is 0
        ch = shape_table[child_idx]
        assert isinstance(ch, ShapeBitMap)
        blit_bitmap(l2r.pixels, l2r.w, l2r.h, ox, 0, ch)
        ox += ch.w
        if l2r.kernings is not None and item < l2r.n_items:
            ox += l2r.kernings[item]
        item += 1


def bake_viewport(
    vp: ShapeViewport,
    ex: int,
    ey: int,
    base: Optional[ShapeBitMap],
    base_x: int,
    base_y: int,
    shape_table: Sequence[Optional[Shape]],
) -> None:
    assert vp.pixels is not None and vp.w and vp.h
    child = shape_table[vp.child_idx]
    if isinstance(child, ShapeL2R) and child.dirty:
        # Transparent paper: bake glyphs only; window supplies base crop.
        bake_l2r(child, None, 0, 0, None, 0, 0, shape_table)
        child.dirty = 0
    for i in range(vp.w * vp.h):
        vp.pixels[i] = TA_PACK66_TRANSPARENT
    blit_base_crop(vp.pixels, vp.w, vp.h, ex, ey, base, base_x, base_y)
    if child is None or getattr(child, "pixels", None) is None:
        return
    assert isinstance(child, (ShapeBitMap, ShapeL2R))
    # Treat child header as BitMap-shaped for blit (w/h/pixels).
    src = ShapeBitMap(w=child.w, h=child.h, pixels=child.pixels)
    if child.w > vp.w:
        period = child.w + TA_PHASE1_SCROLL_GAP
        ox = vp.ox % period
        if ox < 0:
            ox += period
        blit_bitmap(vp.pixels, vp.w, vp.h, -ox, -vp.oy, src)
        blit_bitmap(vp.pixels, vp.w, vp.h, period - ox, -vp.oy, src)
    else:
        blit_bitmap(vp.pixels, vp.w, vp.h, 0, -vp.oy, src)


def bake_swap(swap: ShapeSwap, shape_table: Sequence[Optional[Shape]]) -> None:
    """bind: alias pixels to active child; C: ta_shape_swap_bind."""
    kids = [shape_table[i] for i in swap.child_idx[: swap.n]]
    assert kids and all(isinstance(k, ShapeBitMap) for k in kids)
    assert all(k.w == kids[0].w and k.h == kids[0].h and k.pixels for k in kids)
    active = kids[swap.active]
    assert isinstance(active, ShapeBitMap)
    swap.w, swap.h = active.w, active.h
    swap.pixels = active.pixels  # alias, not copy


def draw_phase1(scene: DrawScene, opts: Phase1Opts) -> None:
    """C: ta_draw_phase1 -- generation *tag* switch for bake."""
    under = (
        scene.shape_table[opts.under_shape_idx]
        if opts.under_shape_idx
        else None
    )
    base = (
        scene.shape_table[opts.base_shape_idx] if opts.base_shape_idx else None
    )
    assert under is None or isinstance(under, ShapeBitMap)
    assert base is None or isinstance(base, ShapeBitMap)

    for u in scene.uilo:  # index 0 = farthest
        hdr = scene.shape_table[u.shape]
        if hdr is None or not hdr.dirty:
            continue
        if hdr.tag == ShapeTag.BITMAP:
            continue  # already has pixels; bake no-op
        if hdr.tag == ShapeTag.L2R:
            assert isinstance(hdr, ShapeL2R)
            use_base = None if u.shape == opts.base_shape_idx else base
            bake_l2r(hdr, under, u.x, u.y, use_base, opts.base_x, opts.base_y,
                     scene.shape_table)
        elif hdr.tag == ShapeTag.VIEWPORT:
            assert isinstance(hdr, ShapeViewport)
            bake_viewport(hdr, u.x, u.y, base, opts.base_x, opts.base_y,
                          scene.shape_table)
        elif hdr.tag == ShapeTag.SWAP:
            assert isinstance(hdr, ShapeSwap)
            bake_swap(hdr, scene.shape_table)
        else:
            raise ValueError(hdr.tag)
```

### Paint: bounding-rect push (after bake)

Paint does not regenerate L2R/Viewport children. It takes a shape that
already exposes `w/h/pixels` (BitMap, baked L2R/Viewport, or bound Swap)
and pushes the **whole exterior** (phase2 rect). TRANSPORT/NAV
`ta_stack_compose` first (base crop + under text + icon), then one push.
Product `glass_push_xy` is a thin wrapper around `backend.push_rect`.

```python
def paint_bitmap(
    dst: List[Pack66], dst_w: int, dst_h: int, ox: int, oy: int, src: ShapeBitMap
) -> None:
    """pack66 over into a compose dst (same blit helper as bake)."""
    blit_bitmap(dst, dst_w, dst_h, ox, oy, src)


def paint_exterior_to_glass(
    ex: int, ey: int, ew: int, eh: int, px: List[Pack66], stride: int, backend
) -> None:
    """Product path: one bounding-rect push (C: glass_push_xy)."""
    backend.push_rect(ex, ey, ew, eh, px, stride)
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

### XY / RLC helpers (`ta_shape_draw`, mechanism-only)

Follow product paint does **not** require XYShape. Layout / golden demos
paint only through `ta_glass_paint`. `TA_SD_TAG_XY` + per-row RLC remain
as mechanism unit coverage in `test_shape_draw` and `test_rlc_badness`
(API contracts, not a parallel render path). Product bounding-rect paint
shipped on `todo:15ee6723` (done); deleting unused RLC trailer APIs later
is optional cleanup.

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
      glass_push_xy(exterior, composed)   # one push_rect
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

# UI demos: Python runner + C test_driver (stdin cmds, stdout PNG paths)
make build/test_driver
.venv/bin/pytest -q -c pytest.ini ../tests/ui/py
REGEN_XY_TIMED=1 .venv/bin/pytest -q -c pytest.ini ../tests/ui/py/test_xy_timed_redraw.py

```

`test_screenshots` loads device `glyphs.bin` + `disintegration_360.rgba`,
paints 360 glass into `build/ui_actual/`, and compares RGB to goldens
(`main_mpd`, `main_playing`, `selecting_overlay`, `kv_view`, `kv_edit`).

### Host unit tests (shape / glass)

C units: `spinme/tests/<subject>/c/`. UI demos: `spinme/tests/ui/py/`
(pytest driving `build/test_driver`). Python shape tests: `spinme/tests/shapes/py/`.
Full suite: `(cd spinme && make test)`.
Inventory: [`../tests/README.md`](../tests/README.md).

All pixel demos use product `ta_glass_paint` only. Start with
`tests/ui/py/test_compose_timed.py` (title Recolor nests + scroll), then
`tests/ui/py/test_xy_timed_redraw.py` (timed digit/letter goldens), then
focused C constructors (`test_text`, `test_viewport`, `test_shape_swap`,
`test_shape_recolor`).

| File | Contract |
|------|----------|
| `test_uilayout.c` | UILayout 32-bit dirty/x/y/shape word; pack66 BitMap in the shape table |
| `test_shape_l2r.c` | Shapepack tag densities (6x5..3x10) and L2R width/height from children |
| `test_shape_swap.c` | Demo: SwapShape binds n equal-size children and shows exactly one active |
| `test_shape_recolor.c` | Demo: RecolorShape remaps from RGB -> to RGB; a2 unchanged |
| `test_shape_draw.c` | SD tagged union + XY RLC glass helpers |
| `test_text.c` | Demo: `ta_text_build` ASCII+glyph map -> ShapeL2R pack+kern stream |
| `test_viewport.c` | Demo: Viewport ox scroll bakes child window; under-image buffer stays intact |
| `tests/ui/py/test_compose_timed.py` | Demo: test_driver + pytest; title Recolor OUTSIDE(red)/INSIDE(blue) + clock ox |
| `tests/ui/py/test_title_clock_update.py` | Demo: clock ms => title dirty vs quiet (no repaint) |
| `test_disi_glyphs_full.c` | Demo: follow glass meta T2B; album `s` top ink matches bottom within RGB tol |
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
| `tests/ui/py/test_xy_timed_redraw.py` | Demo: test_driver + pytest; album 0-9 + title a-j vs `screenshots/xy_timed/` |

## Future directions (PLAN)

### Target paint assembly

Normative **target** org for how paint should assemble (Python IR + emitted C).
Not as-built unless a line says so. Tracking: `todo:7a76d309` (incl. early
WorkItem `objid:004f` for `dirty` / `dirty_c`; IR query landed as
`any_dirty` / `Shape_dirty_dispatch`. Paint 2a/2b IR: `objid:005c`
`paint_local` / `paint_screen` / `clear_dirty`).

1. **update** changes the shape struct only. It adjusts Viewport offsets, can
   pulse colors, can change XYShape coords to move across the screen. Any
   change marks that shape dirty. It never rewrites local `*pixels` and never
   talks to glass.

1.5 **dirty(shape)** -- a shape method that takes a shape. Switch on shape
    type. For most shapes, read the dirty bit. For composites, recursive
    **any**. For Swap (one-or-the-other), follow the selected child. This is
    also a python-text-to-C method (`dirty_c`), assembled into C `dirty()`.

2. **paint** (prefer this name over "draw" for the glass path) always works in
   two internal phases:

2a. **Paint the local buffer** for shapes reachable from Roots: redraw all
    **dirty** ones' local pixmaps only. These pixmaps are local and do
    **not** perform glass compositing. They stay dirty after this phase.

2b. **Paint local buffers onto the screen.** **Only XYShapes are drawn to
    the screen.** Start by drawing the base, then each XYShape composited in
    order (correct first; may be slow -- try it). Foreshadowing: XYShape and
    its one sub-shape sharing the same pixmap looks wasteful. Finally clear
    all shape dirty flags.

**Why this org (kept on purpose):** statements like "only XYShapes reach the
screen" fix the assembly seam -- update/dirty/local bake vs glass write -- so
reviewers and emitters know what the tag switch is for.

#### Type hierarchy (target): screen vs content

Split the Python/C type tree so nesting is illegal by construction, not only
by convention:

| Kind | Role | May nest inside L2R / Viewport / T2B / Recolor / Swap? | Reaches glass in paint 2b? |
|------|------|------------------------------------------------------|----------------------------|
| **ContentShape** (working name) | Local pixmap builders: BitMap, L2R, Viewport, T2B, Recolor, Swap, ... | Yes (subject to each parent's child rules) | **No** -- bake only |
| **XYShape** | Absolute place on the panel (x,y + one content child) | **No** -- XYShape cannot be a child of L2R (or other content composites) | **Yes** -- only XYShapes are drawn to the screen |

Invariants:

- L2R (and other content composites) child idxs are **ContentShape** only.
  An XYShape idx in an L2R pack is a hard error (Python type check + C assert
  / tag reject).
- XYShape has exactly one content child (foreshadowing: may share that child's
  pixmap to avoid a duplicate buffer).
- Roots for paint 2b are XYShapes (plus the base policy), not raw L2Rs.
- Emitters / `dirty_c` / dispatch switches follow the same split (separate
  registries or tagged base classes), so generated C cannot quietly allow
  XY-in-L2R.

Application UI (layer 3) lives under `spinme/shapes/app/`: TITLE Recolor
nest (`TitleCompose`) and Waveshare follow chrome (`FollowChrome`). Follow
chrome is 10 XYShape roots (z-order = slot index) over ContentShape
children -- ZONE is META T2B, ARTIST/ALBUM are empty holes, TITLE wraps
the nest root. Not library tags. Product glass still paints UILayout
exteriors until the cutover WI.

**As-built hint:** the host already has two tables (generation tags vs
`ta_shape_draw` SD tags with `TA_SD_TAG_XY`), and follow paint does not put
SD-XY into L2R -- but product glass still pushes **UILayout exteriors**, not
an XYShape-only root list. The IR hierarchy above is the intended
consolidation.

**Delta vs as-built today (do not blur):**

| Target | As-built today |
|--------|----------------|
| Recursive typed `dirty(shape)` + `dirty_c` | IR: `any_dirty` / `dirty_c` assembled into `Shape_dirty_dispatch` (`todo:7a76d309` objid:004f). Product glass still `hdr->dirty` + static `shadow_higher[]` |
| Local bake with no glass compositing | IR: `paint_local` 2a stays dirty (`todo:7a76d309` objid:005c). Product phase1 often bakes base crop into local L2R/Viewport (`base_shape_idx`); TITLE uses `viewport_no_base` |
| Only XYShapes to screen | IR: `paint()` / `XYShape_paint_screen_dispatch` (`todo:7a76d309` objid:005c). Product still UILayout exteriors + phase2 coverage cull + `push_rect` |
| ContentShape vs XYShape type hierarchy; XY forbidden in L2R | IR (`spinme/shapes/`): ContentShape vs XYShape + `ir_content_reject_xy_tag` (`todo:7a76d309` objid:0056). Product glass still UILayout exteriors; host generation C still two tables |
| Clear dirty at end of paint | IR: `clear_dirty` after 2b (`todo:7a76d309` objid:005c). Product phase2 clears dirty when emitting the push list |
| Base then each XY in order | Partial exterior pushes; TRANSPORT/NAV/TITLE often `stack_compose` scratch |

### Other PLAN rows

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
| Granular RLC bands | Optional XY/RLC test APIs; product uses bounding-rect `push_rect` | **As-built** (`todo:15ee6723` done); further RLC API delete optional |
| HW 2D accel seam | ESP32-P4 PPA fill/blend/SRM under Draw without pack66 rewrite | Research ticket `todo:1fbcad87` (groom); not in host yet |
| Delete retired paint | Drop `retired/uimk2_paint/` / optionally `uimk2/` | Needs explicit delete OK |
| Target paint assembly (above) | update / dirty / paint 2a-2b; XY-only screen | IR 2a/2b linked into host DRAW_CORE and firmware `ta_host` (`todo:7a76d309` objid:005d/005e `ta_ir_glass_paint`). Product pixels still phase1/phase2. objid:0061: nucleus compile SUCCESS (incl. FollowChrome units); USB upload to resolved `cu.usbmodem*` failed (no serial data); `spinme.local` unresolved; Python-authored UI not confirmed on glass |

Permanent non-goals (PLAN + host-map): LVGL; Gaussian calm (Q8 only);
function pointers on shapes or events.
