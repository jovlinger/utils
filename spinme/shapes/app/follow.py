"""FollowChrome -- Waveshare follow chrome as application UI (layer 3).

Name mangling (1:1 with product glass, not a library tag):
  Python FollowChrome              <->  C FollowChrome_struct
  Python FollowSlot / TA_FOLLOW_*  <->  C TA_FOLLOW_*
  Python FollowMetrics             <->  C ta_follow_metrics_t
  Python FollowChrome.place        <->  C ta_follow_chrome_place
  Python FollowChrome.product_place <-> C ta_glass_install_stack overrides
  Python FollowChrome.xy_idx[i]    <->  C TA_GLASS_IDX_FOLLOW_XY0 + i (920+)
  Python FollowChrome.content_idx  <->  C TA_GLASS_IDX_* generation slots
  Python FollowChrome.update       <->  C FollowChrome_update
  Python FollowChrome.draw         <->  C FollowChrome_draw
  Python FollowChrome.paint        <->  C FollowChrome_paint (2a/2b/clear)

Application layer: 10 follow slots as XYShape (paint 2b) wrapping
ContentShape children (bake 2a). TITLE nest is TitleCompose. ZONE is
META T2B; ARTIST/ALBUM are empty holes. FollowChrome is application UI,
so it has no shape tag and no case in the generated shape switches.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Optional, Tuple

from ..bitmap import BitMapShape
from ..constants import TA_SHAPE_MAX
from ..l2r import TA_PACK_TAG_3x10, L2RShape, shapepack_encode
from ..mem import TA_XY_ROOT_LIST_IDX, bind_static_root_list, collect_xy_roots
from ..pack66 import pack66_rgba
from ..paint import PaintPush, paint
from ..shape import ContentShape, Shape, require_content_child, shape_table_set
from ..t2b import TA_T2B_JUSTIFY_LEFT, T2BShape
from ..xy import XYShape
from .title import (
    TA_GLASS_IDX_TITLE_L2R,
    TA_GLASS_IDX_TITLE_RC,
    TA_GLASS_IDX_TITLE_VP,
    TitleCompose,
    TitleRecolorNest,
    body_fixture as title_body_fixture,
)

# Product follow slots. C: ta_follow_chrome.h TA_FOLLOW_*.
TA_FOLLOW_BASE: int = 0
TA_FOLLOW_ZONE: int = 1
TA_FOLLOW_ARTIST: int = 2
TA_FOLLOW_ALBUM: int = 3
TA_FOLLOW_TITLE: int = 4
TA_FOLLOW_VOLUME: int = 5
TA_FOLLOW_TRANSPORT: int = 6
TA_FOLLOW_CLOCK: int = 7
TA_FOLLOW_NAV: int = 8
TA_FOLLOW_DEBUG: int = 9
TA_FOLLOW_N: int = 10

# Product generation idxs. C: ta_draw_glass.h TA_GLASS_IDX_*.
TA_GLASS_IDX_BASE: int = 900
TA_GLASS_IDX_ZONE: int = 901
TA_GLASS_IDX_ARTIST: int = 902
TA_GLASS_IDX_ALBUM: int = 903
TA_GLASS_IDX_VOLUME: int = 906
TA_GLASS_IDX_TRANSPORT: int = 907
TA_GLASS_IDX_CLOCK: int = 908
TA_GLASS_IDX_NAV: int = 910
TA_GLASS_IDX_DEBUG: int = 911
TA_GLASS_IDX_META_T2B: int = 912
TA_GLASS_IDX_EMPTY: int = 913

# IR XY roots for paint 2b (one per follow slot). 10-bit; not product idxs.
TA_GLASS_IDX_FOLLOW_XY0: int = 920

# C: TA_CHROME_ICON_PX / TA_CHROME_NAV_PX.
TA_CHROME_ICON_PX: int = 90
TA_CHROME_NAV_PX: int = 60

# Seed (x,y) before place(). C: k_xy in ta_follow_chrome.c.
_K_XY: Tuple[Tuple[int, int], ...] = (
    (0, 0),
    (20, 40),
    (20, 70),
    (20, 100),
    (20, 140),
    (20, 280),
    (165, 165),
    (20, 310),
    (165, 12),
    (165, 300),
)


def _zeros(n: int = TA_FOLLOW_N) -> List[int]:
    return [0] * n


def _empty_table() -> List[Optional[Shape]]:
    return [None] * TA_SHAPE_MAX


def _glyph(w: int = 2, h: int = 2) -> BitMapShape:
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=w, h=h, pixels=[ink] * (w * h))


def _l2r_line(w: int, h: int, idxs: List[int]) -> L2RShape:
    words: Optional[List[int]] = shapepack_encode(idxs, TA_PACK_TAG_3x10, 8)
    if words is None:
        raise RuntimeError("follow fixture: shapepack_encode failed")
    kern: List[int] = [0] * len(idxs)
    return L2RShape(w=w, h=h, pack=words, kernings=kern, n_items=len(idxs))


@dataclass
class FollowMetrics:
    """Product place metrics. C: ta_follow_metrics_t."""

    panel_w: int = 360
    panel_h: int = 360
    text_x: int = 20
    text_y: int = 40
    text_h: int = 24
    gap: int = 6
    button_y: int = 12
    transport_w: int = TA_CHROME_ICON_PX
    transport_h: int = TA_CHROME_ICON_PX
    nav_w: int = TA_CHROME_NAV_PX
    nav_h: int = TA_CHROME_NAV_PX
    debug_w: int = TA_CHROME_NAV_PX
    debug_h: int = TA_CHROME_NAV_PX


# Documented example in docs/shapes-and-drawing.md Follow chrome slots.
EXAMPLE_METRICS: FollowMetrics = FollowMetrics()

# Device glue defaults (ta_glass_device.cpp) with text_h from glyphs.
DEVICE_METRICS: FollowMetrics = FollowMetrics(
    panel_w=360,
    panel_h=360,
    text_x=24,
    text_y=96,
    text_h=24,
    gap=4,
    button_y=8,
    transport_w=TA_CHROME_ICON_PX,
    transport_h=TA_CHROME_ICON_PX,
    nav_w=TA_CHROME_NAV_PX,
    nav_h=TA_CHROME_NAV_PX,
    debug_w=TA_CHROME_NAV_PX,
    debug_h=TA_CHROME_NAV_PX,
)


def follow_is_high_z_dynamic(slot: int) -> int:
    """C: ta_follow_is_high_z_dynamic. TITLE and CLOCK only."""
    if slot == TA_FOLLOW_CLOCK or slot == TA_FOLLOW_TITLE:
        return 1
    return 0


def follow_accept_hit(slot: int) -> int:
    """C: ta_follow_chrome_build accept_hit. TRANSPORT/VOLUME/NAV/DEBUG."""
    if slot in (
        TA_FOLLOW_TRANSPORT,
        TA_FOLLOW_VOLUME,
        TA_FOLLOW_NAV,
        TA_FOLLOW_DEBUG,
    ):
        return 1
    return 0


def follow_is_hole(slot: int) -> int:
    """Product: ARTIST and ALBUM follow slots are empty holes."""
    if slot == TA_FOLLOW_ARTIST or slot == TA_FOLLOW_ALBUM:
        return 1
    return 0


def body_fixture() -> "FollowChrome":
    """Follow chrome over ContentShape+XYShape (product analog)."""
    title: TitleCompose = title_body_fixture()
    table: List[Optional[Shape]] = title.table
    table[4] = _glyph()
    table[5] = _glyph(w=4, h=4)
    table[TA_GLASS_IDX_ZONE] = _l2r_line(18, 12, [1])
    table[TA_GLASS_IDX_ARTIST] = _l2r_line(18, 12, [2])
    table[TA_GLASS_IDX_ALBUM] = _l2r_line(18, 12, [3])
    table[TA_GLASS_IDX_VOLUME] = _l2r_line(18, 12, [4])
    table[TA_GLASS_IDX_CLOCK] = _l2r_line(18, 12, [4])
    table[TA_GLASS_IDX_BASE] = _glyph(w=8, h=8)
    table[TA_GLASS_IDX_TRANSPORT] = _glyph(w=TA_CHROME_ICON_PX, h=TA_CHROME_ICON_PX)
    table[TA_GLASS_IDX_NAV] = _glyph(w=TA_CHROME_NAV_PX, h=TA_CHROME_NAV_PX)
    table[TA_GLASS_IDX_DEBUG] = _glyph(w=TA_CHROME_NAV_PX, h=TA_CHROME_NAV_PX)
    table[TA_GLASS_IDX_EMPTY] = BitMapShape(
        w=1, h=1, pixels=[pack66_rgba(0, 0, 0, 0)]
    )
    meta_words: Optional[List[int]] = shapepack_encode(
        [TA_GLASS_IDX_ZONE, TA_GLASS_IDX_ARTIST, TA_GLASS_IDX_ALBUM],
        TA_PACK_TAG_3x10,
        8,
    )
    if meta_words is None:
        raise RuntimeError("follow body_fixture: meta shapepack failed")
    table[TA_GLASS_IDX_META_T2B] = T2BShape(
        w=360,
        h=84,
        pack=meta_words,
        kernings=[4, 4, 0],
        n_items=3,
        justify=TA_T2B_JUSTIFY_LEFT,
        radius=180,
        circle_cx=180,
        circle_cy=180,
    )
    app: FollowChrome = FollowChrome(
        nest=TitleRecolorNest.OUTSIDE,
        title=title,
        table=table,
    )
    app.install_xy()
    app.product_place(EXAMPLE_METRICS)
    app.bind_table()
    return app


@dataclass
class FollowChrome:
    """App UI: 10 follow slots as XYShape over ContentShape + TITLE nest."""

    c_struct_name: ClassVar[str] = "FollowChrome_struct"
    c_update_name: ClassVar[str] = "FollowChrome_update"
    c_draw_name: ClassVar[str] = "FollowChrome_draw"
    c_paint_name: ClassVar[str] = "FollowChrome_paint"

    nest: int = TitleRecolorNest.OFF
    n: int = TA_FOLLOW_N
    l2r_idx: int = TA_GLASS_IDX_TITLE_L2R
    vp_idx: int = TA_GLASS_IDX_TITLE_VP
    rc_idx: int = TA_GLASS_IDX_TITLE_RC
    xy_idx: List[int] = field(
        default_factory=lambda: [
            TA_GLASS_IDX_FOLLOW_XY0 + i for i in range(TA_FOLLOW_N)
        ]
    )
    content_idx: List[int] = field(
        default_factory=lambda: [
            TA_GLASS_IDX_BASE,
            TA_GLASS_IDX_META_T2B,
            TA_GLASS_IDX_EMPTY,
            TA_GLASS_IDX_EMPTY,
            TA_GLASS_IDX_TITLE_VP,
            TA_GLASS_IDX_VOLUME,
            TA_GLASS_IDX_TRANSPORT,
            TA_GLASS_IDX_CLOCK,
            TA_GLASS_IDX_NAV,
            TA_GLASS_IDX_DEBUG,
        ]
    )
    x: List[int] = field(default_factory=lambda: [p[0] for p in _K_XY])
    y: List[int] = field(default_factory=lambda: [p[1] for p in _K_XY])
    w: List[int] = field(default_factory=_zeros)
    h: List[int] = field(default_factory=_zeros)
    accept_hit: List[int] = field(
        default_factory=lambda: [follow_accept_hit(i) for i in range(TA_FOLLOW_N)]
    )
    high_z: List[int] = field(
        default_factory=lambda: [
            follow_is_high_z_dynamic(i) for i in range(TA_FOLLOW_N)
        ]
    )
    title: TitleCompose = field(default_factory=TitleCompose)
    table: List[Optional[Shape]] = field(default_factory=_empty_table)

    def title_root_idx(self) -> int:
        """Product title_wire_graph root: Recolor when OUTSIDE else Viewport."""
        if int(self.nest) == TitleRecolorNest.OUTSIDE:
            return int(self.rc_idx)
        return int(self.vp_idx)

    def struct_c(self) -> str:
        """Emit FollowChrome_struct -- app compose, not a library tag."""
        return (
            "/* FollowChrome_struct -- 1:1 Python FollowChrome.\n"
            " * App UI (layer 3). Product analog: ta_follow_chrome + TITLE nest.\n"
            " * Each slot is an XYShape (paint 2b) over a ContentShape child.\n"
            f" * Slot idxs are 10-bit (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
            " */\n"
            "typedef struct FollowChrome_struct {\n"
            "    /* TA_GLASS_TITLE_RC_OFF/OUTSIDE/INSIDE */\n"
            "    uint8_t nest;\n"
            "    /* TA_FOLLOW_N = 10 */\n"
            "    uint8_t n;\n"
            "    /* TA_GLASS_IDX_TITLE_L2R = 905 */\n"
            "    unsigned l2r_idx;\n"
            "    /* TA_GLASS_IDX_TITLE_VP = 904 */\n"
            "    unsigned vp_idx;\n"
            "    /* TA_GLASS_IDX_TITLE_RC = 914 */\n"
            "    unsigned rc_idx;\n"
            "    /* TA_GLASS_IDX_FOLLOW_XY0 + slot; paint 2b roots */\n"
            "    unsigned xy_idx[10];\n"
            "    /* TA_GLASS_IDX_* ContentShape children */\n"
            "    unsigned content_idx[10];\n"
            "    /* panel origin per slot; z-order = index */\n"
            "    int16_t x[10];\n"
            "    int16_t y[10];\n"
            "    uint16_t w[10];\n"
            "    uint16_t h[10];\n"
            "    /* 1 = hit target (TRANSPORT/VOLUME/NAV/DEBUG) */\n"
            "    uint8_t accept_hit[10];\n"
            "    /* 1 = TITLE or CLOCK */\n"
            "    uint8_t high_z[10];\n"
            "    /* Shape_struct *[TA_SHAPE_MAX] */\n"
            "    void **table;\n"
            "} FollowChrome_struct;\n"
        )

    def install_xy(self) -> None:
        """Bind one XYShape per slot over the ContentShape child."""
        i: int
        for i in range(int(self.n)):
            child: Optional[Shape] = self.table[int(self.content_idx[i])]
            if isinstance(child, ContentShape):
                require_content_child(child, "FollowChrome")
            xy: XYShape = XYShape(
                x=int(self.x[i]),
                y=int(self.y[i]),
                w=int(getattr(child, "w", 0)) if child is not None else 0,
                h=int(getattr(child, "h", 0)) if child is not None else 0,
                child_idx=int(self.content_idx[i]),
                share_child_pixmap=1,
            )
            if isinstance(child, ContentShape):
                xy.set_content_child(child, int(self.content_idx[i]))
            self.w[i] = int(xy.w)
            self.h[i] = int(xy.h)
            self.table[int(self.xy_idx[i])] = xy

    def _sync_xy(self) -> None:
        """Copy place arrays onto XYShape slots; TITLE child follows nest."""
        self.content_idx[TA_FOLLOW_TITLE] = self.title_root_idx()
        i: int
        for i in range(int(self.n)):
            xy_obj: Optional[Shape] = self.table[int(self.xy_idx[i])]
            if not isinstance(xy_obj, XYShape):
                continue
            xy_obj.x = int(self.x[i])
            xy_obj.y = int(self.y[i])
            xy_obj.w = int(self.w[i])
            xy_obj.h = int(self.h[i])
            xy_obj.child_idx = int(self.content_idx[i])
            child: Optional[Shape] = self.table[int(self.content_idx[i])]
            if isinstance(child, ContentShape):
                xy_obj.set_content_child(child, int(self.content_idx[i]))

    def place(self, m: FollowMetrics) -> None:
        """Rewrite x/y. C: ta_follow_chrome_place (before glass overrides)."""
        if int(m.text_h) <= 0:
            return
        lines: Tuple[int, int, int, int] = (
            TA_FOLLOW_ZONE,
            TA_FOLLOW_ARTIST,
            TA_FOLLOW_ALBUM,
            TA_FOLLOW_VOLUME,
        )
        y: int = int(m.text_y)
        slot: int
        for slot in lines:
            self.x[slot] = int(m.text_x)
            self.y[slot] = y
            y += int(m.text_h) + int(m.gap)
        self.x[TA_FOLLOW_CLOCK] = int(m.text_x)
        self.y[TA_FOLLOW_CLOCK] = y + int(m.gap)
        tx: int = (int(m.panel_w) - int(m.nav_w)) // 2
        if tx < 0:
            tx = 0
        self.x[TA_FOLLOW_NAV] = tx
        self.y[TA_FOLLOW_NAV] = int(m.button_y)
        tx = (int(m.panel_w) - int(m.transport_w)) // 2
        if tx < 0:
            tx = 0
        ty: int = 0
        if int(m.panel_h) > 0:
            ty = (int(m.panel_h) - int(m.transport_h)) // 2
            if ty < 0:
                ty = 0
        self.x[TA_FOLLOW_TRANSPORT] = tx
        self.y[TA_FOLLOW_TRANSPORT] = ty
        title_y: int = ty + (int(m.transport_h) - int(m.text_h)) // 2
        if title_y < 0:
            title_y = 0
        self.x[TA_FOLLOW_TITLE] = int(m.text_x)
        self.y[TA_FOLLOW_TITLE] = title_y
        dw: int = int(m.debug_w) if int(m.debug_w) > 0 else int(m.nav_w)
        dh: int = int(m.debug_h) if int(m.debug_h) > 0 else int(m.nav_h)
        dx: int = (int(m.panel_w) - dw) // 2
        if dx < 0:
            dx = 0
        dy: int = int(m.panel_h) - dh - 8
        if dy < 0:
            dy = 0
        self.x[TA_FOLLOW_DEBUG] = dx
        self.y[TA_FOLLOW_DEBUG] = dy
        self.x[TA_FOLLOW_BASE] = 0
        self.y[TA_FOLLOW_BASE] = 0
        self.w[TA_FOLLOW_TRANSPORT] = int(m.transport_w)
        self.h[TA_FOLLOW_TRANSPORT] = int(m.transport_h)
        self.w[TA_FOLLOW_NAV] = int(m.nav_w)
        self.h[TA_FOLLOW_NAV] = int(m.nav_h)
        self.w[TA_FOLLOW_DEBUG] = dw
        self.h[TA_FOLLOW_DEBUG] = dh
        self.w[TA_FOLLOW_TITLE] = int(m.panel_w) - int(m.text_x)
        if self.w[TA_FOLLOW_TITLE] < 0:
            self.w[TA_FOLLOW_TITLE] = 0
        self.h[TA_FOLLOW_TITLE] = int(m.text_h)
        self._sync_xy()

    def product_place(self, m: FollowMetrics) -> None:
        """place() plus glass overrides: META ZONE, ARTIST/ALBUM holes, circle."""
        self.place(m)
        self.x[TA_FOLLOW_ZONE] = 0
        self.y[TA_FOLLOW_ZONE] = int(m.text_y)
        self.content_idx[TA_FOLLOW_ZONE] = TA_GLASS_IDX_META_T2B
        self.w[TA_FOLLOW_ZONE] = int(m.panel_w)
        self.x[TA_FOLLOW_ARTIST] = 0
        self.y[TA_FOLLOW_ARTIST] = 0
        self.content_idx[TA_FOLLOW_ARTIST] = TA_GLASS_IDX_EMPTY
        self.w[TA_FOLLOW_ARTIST] = 1
        self.h[TA_FOLLOW_ARTIST] = 1
        self.x[TA_FOLLOW_ALBUM] = 0
        self.y[TA_FOLLOW_ALBUM] = 0
        self.content_idx[TA_FOLLOW_ALBUM] = TA_GLASS_IDX_EMPTY
        self.w[TA_FOLLOW_ALBUM] = 1
        self.h[TA_FOLLOW_ALBUM] = 1
        meta: Optional[Shape] = self.table[TA_GLASS_IDX_META_T2B]
        vol: Optional[Shape] = self.table[TA_GLASS_IDX_VOLUME]
        clk: Optional[Shape] = self.table[TA_GLASS_IDX_CLOCK]
        if isinstance(meta, T2BShape) and int(meta.radius) > 0:
            edge: T2BShape = T2BShape(
                w=int(m.panel_w),
                h=int(meta.h),
                pack=meta.pack,
                kernings=meta.kernings,
                n_items=int(meta.n_items),
                justify=TA_T2B_JUSTIFY_LEFT,
                radius=int(meta.radius),
                circle_cx=int(meta.circle_cx),
                circle_cy=int(meta.circle_cy),
            )
            vol_w: int = int(getattr(vol, "w", 0)) if vol is not None else 0
            clk_w: int = int(getattr(clk, "w", 0)) if clk is not None else 0
            self.x[TA_FOLLOW_VOLUME] = edge.child_ox(
                0, int(self.y[TA_FOLLOW_VOLUME]), vol_w
            )
            self.x[TA_FOLLOW_CLOCK] = edge.child_ox(
                0, int(self.y[TA_FOLLOW_CLOCK]), clk_w
            )
        self._sync_xy()

    def bind_table(self) -> None:
        """Publish table slots into the 10-bit IR Shape table.

        Also stores the 10 XYShape indexes as a shapepack on static root
        TA_XY_ROOT_LIST_IDX (63), so collect_xy_roots reaches them by
        tracing from static roots with idx < 64.
        """
        i: int
        sh: Optional[Shape]
        for i, sh in enumerate(self.table):
            if sh is not None:
                shape_table_set(i, sh)
        bind_static_root_list(
            TA_XY_ROOT_LIST_IDX,
            [int(self.xy_idx[i]) for i in range(int(self.n))],
        )

    def wire(self) -> None:
        """TITLE nest + XY child_idx / x,y from place arrays."""
        self.title.table = self.table
        self.title.nest = int(self.nest)
        self.title.l2r_idx = int(self.l2r_idx)
        self.title.vp_idx = int(self.vp_idx)
        self.title.rc_idx = int(self.rc_idx)
        self.title.wire()
        self._sync_xy()

    def xy_roots(self) -> List[XYShape]:
        """Paint 2b roots in z-order (low index = farthest).

        The indexes come from collect_xy_roots: a recursive trace from the
        static roots whose table index is below 64. Static root 63 holds
        this chrome's XYShape indexes as a shapepack. This is not a scan
        of every table slot for the XYShape tag.
        C twin: ir_collect_xy_roots, used by FollowChrome_paint.
        """
        self.bind_table()
        out: List[XYShape] = []
        idx: int
        for idx in collect_xy_roots():
            xy_obj: Optional[Shape] = self.table[idx] if idx < len(self.table) else None
            if isinstance(xy_obj, XYShape):
                out.append(xy_obj)
        return out

    def update(self, time_millis: int) -> None:
        """Wire nest/place, then update each shape in the shape table.

        TitleCompose.update calls update_all, which updates
        every shape in the table, including the XYShape roots.
        """
        self.wire()
        self.bind_table()
        self.title.update(time_millis)

    def draw(self) -> None:
        """Draw each shape in the shape table. No time_millis.

        TitleCompose.draw calls draw_all, which draws every
        shape in the table, including the XYShape roots.
        """
        self.title.draw()

    def paint(self, pushes: Optional[List[PaintPush]] = None) -> List[PaintPush]:
        """Target paint: 2a local bake, 2b XY screen in z-order, clear dirty."""
        self.wire()
        return paint(self.xy_roots(), pushes)

    def update_c(self) -> str:
        raise NotImplementedError("emitters_c.install_follow binds update_c")

    def draw_c(self) -> str:
        raise NotImplementedError("emitters_c.install_follow binds draw_c")

    def paint_c(self) -> str:
        raise NotImplementedError("emitters_c.install_follow binds paint_c")


from .emitters_c import install_follow  # noqa: E402

install_follow(FollowChrome)
