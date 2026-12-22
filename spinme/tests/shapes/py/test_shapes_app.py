"""Python shape tests combined by subject."""

from __future__ import annotations
from shapes.shape import draw_all, is_dirty, registered_shape_classes, shape_table_clear, shape_table_get, shape_table_set, update_all

# ---- from test_compose.py ----
"""Iteration 3: Python composition of library shapes (idx table).

Application-layer spirit without collapsing into library classes: a 10-bit
slot table holds BitMap glyphs, an L2R row, a scrolling Viewport, and a
Recolor nest (TITLE Recolor OUTSIDE analog), plus a Swap/T2B META analog.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


from typing import List, Optional
import unittest
from pathlib import Path

from shapes import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SWAP_MAX,
    BitMapShape,
    ContentShape,
    L2RShape,
    RecolorShape,
    Shape,
    SwapShape,
    T2BShape,
    ViewportShape,
    XYShape,
)
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_encode
from shapes.pack66 import pack66_rgba
from shapes.t2b import TA_T2B_JUSTIFY_LEFT
from shapes.viewport import ViewportMotion


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent

# Product analog idxs live in the 900s (ta_draw_glass.h). Tests use the same
# numbers so composition is 10-bit-table identity, not PyObject identity.
IDX_GLYPH_A: int = 1
IDX_GLYPH_B: int = 2
IDX_GLYPH_C: int = 3
IDX_TITLE_L2R: int = 905
IDX_TITLE_VP: int = 904
IDX_TITLE_RC: int = 914
IDX_ZONE: int = 901
IDX_ARTIST: int = 902
IDX_ALBUM: int = 903
IDX_META_T2B: int = 912
IDX_SWAP: int = 909


def _compose_glyph(w: int = 2, h: int = 2) -> BitMapShape:
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=w, h=h, pixels=[ink] * (w * h))


def _compose_title_table() -> List[Optional[Shape]]:
    """Recolor o Viewport o L2R of three BitMaps -- TITLE nest OUTSIDE."""
    table: List[Optional[Shape]] = [None] * TA_SHAPE_MAX
    table[IDX_GLYPH_A] = _compose_glyph()
    table[IDX_GLYPH_B] = _compose_glyph()
    table[IDX_GLYPH_C] = _compose_glyph()
    words = shapepack_encode(
        [IDX_GLYPH_A, IDX_GLYPH_B, IDX_GLYPH_C], TA_PACK_TAG_3x10, 8
    )
    assert words is not None
    table[IDX_TITLE_L2R] = L2RShape(
        w=18, h=12, pack=words, kernings=[1, -1, 0], n_items=3
    )
    table[IDX_TITLE_VP] = ViewportShape(
        w=312,
        h=24,
        child_idx=IDX_TITLE_L2R,
        motion=ViewportMotion.LEFT2RIGHT,
        millisperpix=140,
    )
    table[IDX_TITLE_RC] = RecolorShape(
        w=312,
        h=24,
        pixels=[0] * (312 * 24),
        child_idx=IDX_TITLE_VP,
        from_r6=0x3F,
        from_g6=0x3F,
        from_b6=0x3F,
        to_r6=0x3F,
        to_g6=0,
        to_b6=0,
    )
    return table


def _compose_meta_table() -> List[Optional[Shape]]:
    """Swap of follow-page T2B (ZONE+ARTIST+ALBUM) -- META analog."""
    table: List[Optional[Shape]] = [None] * TA_SHAPE_MAX
    table[IDX_ZONE] = _compose_glyph(w=4, h=8)
    table[IDX_ARTIST] = _compose_glyph(w=4, h=8)
    table[IDX_ALBUM] = _compose_glyph(w=4, h=8)
    words = shapepack_encode(
        [IDX_ZONE, IDX_ARTIST, IDX_ALBUM], TA_PACK_TAG_3x10, 8
    )
    assert words is not None
    table[IDX_META_T2B] = T2BShape(
        w=10,
        h=27,
        pack=words,
        kernings=[2, 1, 0],
        n_items=3,
        justify=TA_T2B_JUSTIFY_LEFT,
    )
    idxs: List[int] = [0] * TA_SWAP_MAX
    idxs[0] = IDX_META_T2B
    table[IDX_SWAP] = SwapShape(w=10, h=27, n=1, active=0, child_idx=idxs)
    return table


def _compose_occupied(table: List[Optional[Shape]]) -> List[Shape]:
    return [s for s in table if s is not None]


class ComposeLayerTests(unittest.TestCase):

    def test_title_nest_uses_10bit_product_idxs(self) -> None:
        self.assertEqual(TA_SHAPE_MAX, 1024)
        self.assertEqual(TA_SD_SLOTS, 1024)
        for idx in (
            IDX_TITLE_L2R,
            IDX_TITLE_VP,
            IDX_TITLE_RC,
            IDX_META_T2B,
            IDX_SWAP,
        ):
            self.assertGreaterEqual(idx, 0)
            self.assertLess(idx, TA_SHAPE_MAX)
            self.assertEqual(idx, idx & 0x3FF)

    def test_title_recolor_outside_child_graph(self) -> None:
        table = _compose_title_table()
        l2r = table[IDX_TITLE_L2R]
        vp = table[IDX_TITLE_VP]
        rc = table[IDX_TITLE_RC]
        assert isinstance(l2r, L2RShape)
        assert isinstance(vp, ViewportShape)
        assert isinstance(rc, RecolorShape)
        self.assertEqual(vp.child_idx, IDX_TITLE_L2R)
        self.assertEqual(rc.child_idx, IDX_TITLE_VP)
        self.assertEqual(l2r.n_items, 3)
        self.assertIsInstance(table[IDX_GLYPH_A], BitMapShape)

    def test_title_dispatch_update_only_viewport_dirties_on_scroll(self) -> None:
        table = _compose_title_table()
        vp = table[IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        vp.ox = 0
        shape_table_clear()
        for idx, shape in enumerate(table):
            shape_table_set(idx, shape)
        for shape in _compose_occupied(table):
            shape.dirty = 1
        self.assertIsNone(update_all(140))
        self.assertEqual(vp.ox, 1)
        self.assertEqual(vp.dirty, 1)
        for idx, shape in enumerate(table):
            if shape is None or idx == IDX_TITLE_VP:
                continue
            self.assertEqual(shape.dirty, 0, f"idx {idx}")

    def test_title_same_now_is_quiet(self) -> None:
        table = _compose_title_table()
        vp = table[IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        shape_table_clear()
        for idx, shape in enumerate(table):
            shape_table_set(idx, shape)
        update_all(140)
        self.assertEqual(vp.dirty, 1)
        update_all(140)
        self.assertEqual(vp.ox, 1)
        self.assertEqual(vp.dirty, 0)

    def test_title_dispatch_draw_clears_all_dirty(self) -> None:
        table = _compose_title_table()
        vp = table[IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        shape_table_clear()
        for idx, shape in enumerate(table):
            shape_table_set(idx, shape)
        update_all(280)
        self.assertEqual(vp.dirty, 1)
        self.assertIsNone(draw_all())
        for shape in _compose_occupied(table):
            self.assertEqual(shape.dirty, 0)

    def test_meta_t2b_under_swap_dispatch(self) -> None:
        table = _compose_meta_table()
        t2b = table[IDX_META_T2B]
        sw = table[IDX_SWAP]
        assert isinstance(t2b, T2BShape)
        assert isinstance(sw, SwapShape)
        self.assertEqual(sw.child_idx[0], IDX_META_T2B)
        self.assertEqual(t2b.n_items, 3)
        shape_table_clear()
        for idx, shape in enumerate(table):
            shape_table_set(idx, shape)
        for shape in _compose_occupied(table):
            shape.dirty = 1
        update_all(999)
        for shape in _compose_occupied(table):
            self.assertEqual(shape.dirty, 0)
            shape.dirty = 1
        draw_all()
        for shape in _compose_occupied(table):
            self.assertEqual(shape.dirty, 0)

    def test_compose_does_not_register_an_app_tag(self) -> None:
        """Composition is idx wiring, not a library shape tag."""
        names = [c.__name__ for c in registered_shape_classes(ContentShape)]
        self.assertEqual(
            names,
            [
                "BitMapShape",
                "L2RShape",
                "ViewportShape",
                "SwapShape",
                "T2BShape",
                "RecolorShape",
            ],
        )
        tags = [int(c.enum_value) for c in registered_shape_classes(ContentShape)]
        self.assertEqual(tags, [1, 2, 3, 4, 5, 6])
        union = [c.__name__ for c in registered_shape_classes()]
        self.assertIn("XYShape", union)
        self.assertNotIn("TitleCompose", union)
        self.assertTrue(issubclass(XYShape, Shape))

# ---- from test_app_title.py ----
"""Iteration 4: minimal app UI TITLE compose (Python + emitted C).

Does not touch spinme/host/tests (frozen C/golden regression gate).
Does not register a library shape tag (ContentShape 1..6 plus XY=7).
"""


import inspect
import unittest
from pathlib import Path

from shapes import Shape
from shapes.app.title import (
    TA_GLASS_IDX_TITLE_L2R,
    TA_GLASS_IDX_TITLE_RC,
    TA_GLASS_IDX_TITLE_VP,
    TitleCompose,
    TitleRecolorNest,
    body_fixture as title_body_fixture,
)
from shapes.app.emitters_c import title_draw_c, title_update_c
from shapes.gen_c_methods import render_title_compose
from shapes.recolor import RecolorShape
from shapes.viewport import ViewportShape


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


class TitleComposeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app: TitleCompose = title_body_fixture()


    def test_not_a_library_shape_tag(self) -> None:
        names = [c.__name__ for c in registered_shape_classes()]
        self.assertNotIn("TitleCompose", names)
        from shapes import ContentShape

        self.assertEqual(len(registered_shape_classes(ContentShape)), 6)
        self.assertEqual(len(names), 7)

    def test_product_idxs_are_10bit(self) -> None:
        self.assertEqual(self.app.l2r_idx, TA_GLASS_IDX_TITLE_L2R)
        self.assertEqual(self.app.vp_idx, TA_GLASS_IDX_TITLE_VP)
        self.assertEqual(self.app.rc_idx, TA_GLASS_IDX_TITLE_RC)
        self.assertEqual(TA_GLASS_IDX_TITLE_L2R, 905)
        self.assertEqual(TA_GLASS_IDX_TITLE_VP, 904)
        self.assertEqual(TA_GLASS_IDX_TITLE_RC, 914)
        for idx in (905, 904, 914):
            self.assertEqual(idx, idx & 0x3FF)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(TitleCompose.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(TitleCompose.draw).parameters),
            ["self"],
        )

    def test_emitters_from_app_emitters_file(self) -> None:
        self.assertEqual(TitleCompose.update_c.__module__, "shapes.app.emitters_c")
        self.assertEqual(TitleCompose.draw_c.__module__, "shapes.app.emitters_c")
        self.assertIs(TitleCompose.update_c, title_update_c)
        self.assertIs(TitleCompose.draw_c, title_draw_c)

    def test_wire_outside_matches_product(self) -> None:
        self.app.nest = TitleRecolorNest.OUTSIDE
        self.app.wire()
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        rc = self.app.table[TA_GLASS_IDX_TITLE_RC]
        assert isinstance(vp, ViewportShape)
        assert isinstance(rc, RecolorShape)
        self.assertEqual(vp.child_idx, TA_GLASS_IDX_TITLE_L2R)
        self.assertEqual(rc.child_idx, TA_GLASS_IDX_TITLE_VP)

    def test_wire_inside_matches_product(self) -> None:
        self.app.nest = TitleRecolorNest.INSIDE
        self.app.wire()
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        rc = self.app.table[TA_GLASS_IDX_TITLE_RC]
        assert isinstance(vp, ViewportShape)
        assert isinstance(rc, RecolorShape)
        self.assertEqual(rc.child_idx, TA_GLASS_IDX_TITLE_L2R)
        self.assertEqual(vp.child_idx, TA_GLASS_IDX_TITLE_RC)

    def test_wire_off_matches_product(self) -> None:
        self.app.nest = TitleRecolorNest.OFF
        self.app.wire()
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        rc = self.app.table[TA_GLASS_IDX_TITLE_RC]
        assert isinstance(vp, ViewportShape)
        assert isinstance(rc, RecolorShape)
        self.assertEqual(vp.child_idx, TA_GLASS_IDX_TITLE_L2R)
        self.assertEqual(rc.child_idx, TA_GLASS_IDX_TITLE_L2R)

    def test_update_scrolls_viewport_and_clears_static_dirty(self) -> None:
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        vp.ox = 0
        self.assertIsNone(self.app.update(140))
        self.assertEqual(vp.ox, 1)
        self.assertEqual(vp.dirty, 1)
        l2r = self.app.table[TA_GLASS_IDX_TITLE_L2R]
        rc = self.app.table[TA_GLASS_IDX_TITLE_RC]
        assert l2r is not None and rc is not None
        self.assertEqual(l2r.dirty, 0)
        self.assertEqual(rc.dirty, 0)

    def test_draw_clears_viewport_dirty(self) -> None:
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        self.app.update(280)
        self.assertEqual(vp.dirty, 1)
        self.assertIsNone(self.app.draw())
        self.assertEqual(vp.dirty, 0)

    def test_update_c_draw_c_void_and_bakes_idxs(self) -> None:
        update_c: str = self.app.update_c()
        draw_c: str = self.app.draw_c()
        self.assertIn(
            "void TitleCompose_update(TitleCompose_struct *self, uint32_t time_millis)", update_c
        )
        self.assertNotIn("bool TitleCompose_update", update_c)
        self.assertIn("void TitleCompose_draw(TitleCompose_struct *self)", draw_c)
        self.assertNotIn(
            "void TitleCompose_draw(TitleCompose_struct *self, uint32_t time_millis)", draw_c
        )
        self.assertIn("l2r_idx=905", update_c)
        self.assertIn("vp_idx=904", update_c)
        self.assertIn("rc_idx=914", update_c)
        self.assertIn("nest=OUTSIDE", update_c)
        self.assertIn("TitleCompose_wire", update_c)
        self.assertIn("update_all", update_c)
        self.assertIn("draw_all", draw_c)

    def test_generated_file_matches_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "dispatch.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertIn(render_title_compose().rstrip(), text)
        self.assertIn(self.app.update_c().rstrip(), text)
        self.assertIn(self.app.draw_c().rstrip(), text)
        header: str = (_SHAPES_DIR / "lib" / "ta_shape_dispatch.h").read_text(
            encoding="ascii"
        )
        self.assertIn('#include "ta_shape_dispatch.h"', text)
        self.assertIn(self.app.struct_c().rstrip(), header)
        self.assertNotIn("typedef struct TitleCompose_struct", text)

    def test_makefile_regen_includes_app_title(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        shapes_mk: str = (_SHAPES_DIR / "Makefile").read_text(encoding="ascii")
        host_mk: str = (_SPINME_DIR / "host" / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("dispatch.gen.c", mk)
        self.assertIn("test_shapes_app.py", mk)
        self.assertIn("dispatch.gen.c", shapes_mk)
        self.assertIn("dispatch.gen.c", host_mk)
        self.assertIn("app/title.py", shapes_mk)
        self.assertIn("app/emitters_c.py", shapes_mk)

# ---- from test_app_follow.py ----
"""Application UI: FollowChrome over ContentShape + XYShape.

Does not touch spinme/host/tests (frozen C/golden regression gate).
Does not register a library shape tag (ContentShape 1..6 plus XY=7).
"""


import inspect
import unittest
from pathlib import Path
from typing import List, Optional, Tuple

from shapes import ContentShape, Shape, XYShape
from shapes.app.emitters_c import follow_draw_c, follow_paint_c, follow_update_c
from shapes.app.follow import (
    DEVICE_METRICS,
    EXAMPLE_METRICS,
    FollowChrome,
    TA_FOLLOW_ALBUM,
    TA_FOLLOW_ARTIST,
    TA_FOLLOW_BASE,
    TA_FOLLOW_CLOCK,
    TA_FOLLOW_DEBUG,
    TA_FOLLOW_N,
    TA_FOLLOW_NAV,
    TA_FOLLOW_TITLE,
    TA_FOLLOW_TRANSPORT,
    TA_FOLLOW_VOLUME,
    TA_FOLLOW_ZONE,
    TA_GLASS_IDX_EMPTY,
    TA_GLASS_IDX_FOLLOW_XY0,
    TA_GLASS_IDX_META_T2B,
    body_fixture as follow_body_fixture,
    follow_accept_hit,
    follow_is_high_z_dynamic,
    follow_is_hole,
)
from shapes.app.title import (
    TA_GLASS_IDX_TITLE_L2R,
    TA_GLASS_IDX_TITLE_RC,
    TA_GLASS_IDX_TITLE_VP,
    TitleRecolorNest,
)
from shapes.gen_c_methods import render_follow_chrome
from shapes.t2b import T2BShape
from shapes.viewport import ViewportShape


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


class FollowChromeTests(unittest.TestCase):
    def setUp(self) -> None:
        shape_table_clear()
        self.app: FollowChrome = follow_body_fixture()

    def tearDown(self) -> None:
        shape_table_clear()


    def test_not_a_library_shape_tag(self) -> None:
        names: List[str] = [c.__name__ for c in registered_shape_classes()]
        self.assertNotIn("FollowChrome", names)
        self.assertNotIn("TitleCompose", names)
        self.assertEqual(len(registered_shape_classes(ContentShape)), 6)
        self.assertEqual(len(names), 7)

    def test_ten_slots_match_product(self) -> None:
        self.assertEqual(TA_FOLLOW_N, 10)
        self.assertEqual(self.app.n, 10)
        self.assertEqual(len(self.app.xy_idx), 10)
        self.assertEqual(self.app.xy_idx[0], TA_GLASS_IDX_FOLLOW_XY0)
        self.assertEqual(self.app.xy_idx[9], TA_GLASS_IDX_FOLLOW_XY0 + 9)
        for idx in self.app.xy_idx + self.app.content_idx:
            self.assertEqual(int(idx), int(idx) & 0x3FF)

    def test_holes_and_high_z_and_hits(self) -> None:
        self.assertEqual(follow_is_hole(TA_FOLLOW_ARTIST), 1)
        self.assertEqual(follow_is_hole(TA_FOLLOW_ALBUM), 1)
        self.assertEqual(follow_is_hole(TA_FOLLOW_ZONE), 0)
        self.assertEqual(follow_is_high_z_dynamic(TA_FOLLOW_TITLE), 1)
        self.assertEqual(follow_is_high_z_dynamic(TA_FOLLOW_CLOCK), 1)
        self.assertEqual(follow_is_high_z_dynamic(TA_FOLLOW_BASE), 0)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_TRANSPORT), 1)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_VOLUME), 1)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_NAV), 1)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_DEBUG), 1)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_TITLE), 0)

    def test_place_matches_documented_example(self) -> None:
        self.app.place(EXAMPLE_METRICS)
        self.assertEqual(self.app.x[TA_FOLLOW_BASE], 0)
        self.assertEqual(self.app.y[TA_FOLLOW_BASE], 0)
        self.assertEqual(self.app.x[TA_FOLLOW_ZONE], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_ZONE], 40)
        self.assertEqual(self.app.x[TA_FOLLOW_ARTIST], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_ARTIST], 70)
        self.assertEqual(self.app.x[TA_FOLLOW_ALBUM], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_ALBUM], 100)
        self.assertEqual(self.app.x[TA_FOLLOW_VOLUME], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_VOLUME], 130)
        self.assertEqual(self.app.x[TA_FOLLOW_CLOCK], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_CLOCK], 166)
        self.assertEqual(self.app.x[TA_FOLLOW_NAV], 150)
        self.assertEqual(self.app.y[TA_FOLLOW_NAV], 12)
        self.assertEqual(self.app.x[TA_FOLLOW_TRANSPORT], 135)
        self.assertEqual(self.app.y[TA_FOLLOW_TRANSPORT], 135)
        self.assertEqual(self.app.x[TA_FOLLOW_TITLE], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_TITLE], 168)
        self.assertEqual(self.app.x[TA_FOLLOW_DEBUG], 150)
        self.assertEqual(self.app.y[TA_FOLLOW_DEBUG], 292)

    def test_product_place_zone_holes_and_circle(self) -> None:
        self.app.product_place(EXAMPLE_METRICS)
        self.assertEqual(self.app.x[TA_FOLLOW_ZONE], 0)
        self.assertEqual(self.app.y[TA_FOLLOW_ZONE], 40)
        self.assertEqual(self.app.content_idx[TA_FOLLOW_ZONE], TA_GLASS_IDX_META_T2B)
        self.assertEqual(self.app.content_idx[TA_FOLLOW_ARTIST], TA_GLASS_IDX_EMPTY)
        self.assertEqual(self.app.content_idx[TA_FOLLOW_ALBUM], TA_GLASS_IDX_EMPTY)
        self.assertEqual(self.app.x[TA_FOLLOW_ARTIST], 0)
        self.assertEqual(self.app.y[TA_FOLLOW_ALBUM], 0)
        meta: Optional[Shape] = self.app.table[TA_GLASS_IDX_META_T2B]
        self.assertIsInstance(meta, T2BShape)
        assert isinstance(meta, T2BShape)
        vol: Optional[Shape] = self.app.table[self.app.content_idx[TA_FOLLOW_VOLUME]]
        clk: Optional[Shape] = self.app.table[self.app.content_idx[TA_FOLLOW_CLOCK]]
        vol_w: int = int(getattr(vol, "w", 0))
        clk_w: int = int(getattr(clk, "w", 0))
        edge: T2BShape = T2BShape(
            w=EXAMPLE_METRICS.panel_w,
            h=int(meta.h),
            pack=meta.pack,
            kernings=meta.kernings,
            n_items=int(meta.n_items),
            justify=meta.justify,
            radius=int(meta.radius),
            circle_cx=int(meta.circle_cx),
            circle_cy=int(meta.circle_cy),
        )
        self.assertEqual(
            self.app.x[TA_FOLLOW_VOLUME],
            edge.child_ox(0, int(self.app.y[TA_FOLLOW_VOLUME]), vol_w),
        )
        self.assertEqual(
            self.app.x[TA_FOLLOW_CLOCK],
            edge.child_ox(0, int(self.app.y[TA_FOLLOW_CLOCK]), clk_w),
        )

    def test_xy_roots_are_xyshape_over_content(self) -> None:
        seen: List[int] = [0]

        def check(acc: int, xy: Optional[object]) -> int:
            self.assertIsInstance(xy, XYShape)
            assert isinstance(xy, XYShape)
            child: Optional[Shape] = self.app.table[int(xy.child_idx)]
            self.assertIsInstance(child, ContentShape)
            self.assertNotIsInstance(child, XYShape)
            self.assertEqual(xy.x, self.app.x[acc])
            self.assertEqual(xy.y, self.app.y[acc])
            return acc + 1

        count: int = self.app.fold_xy(check, seen[0])
        self.assertEqual(count, TA_FOLLOW_N)

    def test_title_outside_root_is_recolor(self) -> None:
        self.app.nest = TitleRecolorNest.OUTSIDE
        self.app.wire()
        self.assertEqual(self.app.title_root_idx(), TA_GLASS_IDX_TITLE_RC)
        self.assertEqual(
            self.app.content_idx[TA_FOLLOW_TITLE], TA_GLASS_IDX_TITLE_RC
        )
        title_xy: Optional[Shape] = self.app.table[
            self.app.xy_idx[TA_FOLLOW_TITLE]
        ]
        self.assertIsInstance(title_xy, XYShape)
        assert isinstance(title_xy, XYShape)
        self.assertEqual(title_xy.child_idx, TA_GLASS_IDX_TITLE_RC)

    def test_title_off_root_is_viewport(self) -> None:
        self.app.nest = TitleRecolorNest.OFF
        self.app.wire()
        self.assertEqual(self.app.title_root_idx(), TA_GLASS_IDX_TITLE_VP)
        vp: Optional[Shape] = self.app.table[TA_GLASS_IDX_TITLE_VP]
        self.assertIsInstance(vp, ViewportShape)
        assert isinstance(vp, ViewportShape)
        self.assertEqual(vp.child_idx, TA_GLASS_IDX_TITLE_L2R)

    def test_python_update_draw_paint_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(FollowChrome.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(FollowChrome.draw).parameters),
            ["self"],
        )
        self.assertEqual(
            list(inspect.signature(FollowChrome.paint).parameters),
            ["self", "pushes"],
        )

    def test_emitters_from_app_emitters_file(self) -> None:
        self.assertEqual(FollowChrome.update_c.__module__, "shapes.app.emitters_c")
        self.assertEqual(FollowChrome.draw_c.__module__, "shapes.app.emitters_c")
        self.assertEqual(FollowChrome.paint_c.__module__, "shapes.app.emitters_c")
        self.assertIs(FollowChrome.update_c, follow_update_c)
        self.assertIs(FollowChrome.draw_c, follow_draw_c)
        self.assertIs(FollowChrome.paint_c, follow_paint_c)

    def test_update_scrolls_title_viewport(self) -> None:
        vp: Optional[Shape] = self.app.table[TA_GLASS_IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        vp.ox = 0
        self.assertIsNone(self.app.update(140))
        self.assertEqual(vp.ox, 1)
        self.assertEqual(vp.dirty, 1)

    def test_paint_2b_xy_only_z_order(self) -> None:
        i: int
        for i in range(TA_FOLLOW_N):
            xy_obj: Optional[Shape] = self.app.table[self.app.xy_idx[i]]
            assert isinstance(xy_obj, XYShape)
            child: Optional[Shape] = self.app.table[int(xy_obj.child_idx)]
            if child is not None:
                child.dirty = 1
            xy_obj.dirty = 1
        pushes = self.app.paint()
        self.assertEqual(len(pushes), TA_FOLLOW_N)
        got_xy: List[Tuple[int, int]] = [(int(p[0]), int(p[1])) for p in pushes]
        want_xy: List[Tuple[int, int]] = [
            (int(self.app.x[i]), int(self.app.y[i])) for i in range(TA_FOLLOW_N)
        ]
        self.assertEqual(got_xy, want_xy)
        for i in range(TA_FOLLOW_N):
            xy_obj = self.app.table[self.app.xy_idx[i]]
            assert isinstance(xy_obj, XYShape)
            self.assertEqual(xy_obj.dirty, 0)

    def test_device_metrics_seeds_product_layout(self) -> None:
        self.app.product_place(DEVICE_METRICS)
        self.assertEqual(self.app.x[TA_FOLLOW_ZONE], 0)
        self.assertEqual(self.app.y[TA_FOLLOW_ZONE], 96)
        self.assertEqual(self.app.x[TA_FOLLOW_TITLE], 24)
        self.assertEqual(self.app.y[TA_FOLLOW_NAV], 8)

    def test_update_c_draw_c_paint_c_void_and_bakes_idxs(self) -> None:
        update_c: str = self.app.update_c()
        draw_c: str = self.app.draw_c()
        paint_c: str = self.app.paint_c()
        struct_c: str = self.app.struct_c()
        self.assertIn(
            "void FollowChrome_update(FollowChrome_struct *self, uint32_t time_millis)",
            update_c,
        )
        self.assertNotIn("bool FollowChrome_update", update_c)
        self.assertIn("void FollowChrome_draw(FollowChrome_struct *self)", draw_c)
        self.assertNotIn(
            "void FollowChrome_draw(FollowChrome_struct *self, uint32_t time_millis)", draw_c
        )
        self.assertIn("void FollowChrome_paint(FollowChrome_struct *self)", paint_c)
        self.assertIn("TitleCompose_update", update_c)
        self.assertIn("XYShape_paint_screen_dispatch", paint_c)
        self.assertIn("XYShape_paint_local_dispatch", paint_c)
        self.assertIn("XYShape_clear_dirty_dispatch", paint_c)
        self.assertIn("FollowChrome_wire_xy", update_c)
        self.assertIn("nest=OUTSIDE", update_c)
        self.assertIn("    /* TA_FOLLOW_N = 10 */\n    uint8_t n;", struct_c)
        self.assertIn(
            "    /* TA_GLASS_IDX_FOLLOW_XY0 + slot; paint 2b roots */\n"
            "    unsigned xy_idx[10];",
            struct_c,
        )
        self.assertIn("/* TA_FOLLOW_N */\n#define FollowChrome_N 10", update_c)
        self.assertNotIn("case FollowChrome", update_c)

    def test_generated_file_matches_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "dispatch.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertIn(render_follow_chrome().rstrip(), text)
        self.assertIn(self.app.update_c().rstrip(), text)
        self.assertIn(self.app.draw_c().rstrip(), text)
        self.assertIn(self.app.paint_c().rstrip(), text)
        header: str = (_SHAPES_DIR / "lib" / "ta_shape_dispatch.h").read_text(
            encoding="ascii"
        )
        self.assertIn('#include "ta_shape_dispatch.h"', text)
        self.assertIn(self.app.struct_c().rstrip(), header)
        self.assertNotIn("typedef struct FollowChrome_struct", text)

    def test_makefile_regen_includes_app_follow(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        shapes_mk: str = (_SHAPES_DIR / "Makefile").read_text(encoding="ascii")
        host_mk: str = (_SPINME_DIR / "host" / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("dispatch.gen.c", mk)
        self.assertIn("test_shapes_app.py", mk)
        self.assertIn("dispatch.gen.c", shapes_mk)
        self.assertIn("dispatch.gen.c", host_mk)
        self.assertIn("app/follow.py", shapes_mk)
        self.assertIn("app/emitters_c.py", shapes_mk)
        fw_readme: str = (
            _SPINME_DIR
            / "firmware"
            / "waveshare-knob-touch-lcd-1.8"
            / "src"
            / "ta_host"
            / "README.md"
        ).read_text(encoding="ascii")
        self.assertIn("dispatch.gen.c", fw_readme)


if __name__ == "__main__":
    unittest.main()
