"""Iteration 3: Python composition of library shapes (idx table).

Application-layer spirit without collapsing into library classes: a 10-bit
slot table holds BitMap glyphs, an L2R row, a scrolling Viewport, and a
Recolor nest (TITLE Recolor OUTSIDE analog), plus a Swap/T2B META analog.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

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


def _glyph(w: int = 2, h: int = 2) -> BitMapShape:
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=w, h=h, pixels=[ink] * (w * h))


def _title_table() -> List[Optional[Shape]]:
    """Recolor o Viewport o L2R of three BitMaps -- TITLE nest OUTSIDE."""
    table: List[Optional[Shape]] = [None] * TA_SHAPE_MAX
    table[IDX_GLYPH_A] = _glyph()
    table[IDX_GLYPH_B] = _glyph()
    table[IDX_GLYPH_C] = _glyph()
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


def _meta_table() -> List[Optional[Shape]]:
    """Swap of follow-page T2B (ZONE+ARTIST+ALBUM) -- META analog."""
    table: List[Optional[Shape]] = [None] * TA_SHAPE_MAX
    table[IDX_ZONE] = _glyph(w=4, h=8)
    table[IDX_ARTIST] = _glyph(w=4, h=8)
    table[IDX_ALBUM] = _glyph(w=4, h=8)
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


def _occupied(table: List[Optional[Shape]]) -> List[Shape]:
    return [s for s in table if s is not None]


class ComposeLayerTests(unittest.TestCase):
    def test_does_not_live_under_host_tests(self) -> None:
        host_tests: Path = _SPINME_DIR / "host" / "tests"
        self.assertTrue(host_tests.is_dir())
        here: str = str(Path(__file__).resolve())
        self.assertNotIn("/host/tests/", here)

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
        table = _title_table()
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
        table = _title_table()
        vp = table[IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        vp.ox = 0
        for shape in _occupied(table):
            shape.dirty = 1
            self.assertIsNone(Shape.dispatch_update(shape, 140))
        self.assertEqual(vp.ox, 1)
        self.assertEqual(vp.dirty, 1)
        for idx, shape in enumerate(table):
            if shape is None or idx == IDX_TITLE_VP:
                continue
            self.assertEqual(shape.dirty, 0, f"idx {idx}")

    def test_title_same_now_is_quiet(self) -> None:
        table = _title_table()
        vp = table[IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        Shape.dispatch_update(vp, 140)
        self.assertEqual(vp.dirty, 1)
        Shape.dispatch_update(vp, 140)
        self.assertEqual(vp.ox, 1)
        self.assertEqual(vp.dirty, 0)

    def test_title_dispatch_draw_clears_all_dirty(self) -> None:
        table = _title_table()
        vp = table[IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        Shape.dispatch_update(vp, 280)
        self.assertEqual(vp.dirty, 1)
        for shape in _occupied(table):
            self.assertIsNone(Shape.dispatch_draw(shape))
            self.assertEqual(shape.dirty, 0)

    def test_meta_t2b_under_swap_dispatch(self) -> None:
        table = _meta_table()
        t2b = table[IDX_META_T2B]
        sw = table[IDX_SWAP]
        assert isinstance(t2b, T2BShape)
        assert isinstance(sw, SwapShape)
        self.assertEqual(sw.child_idx[0], IDX_META_T2B)
        self.assertEqual(t2b.n_items, 3)
        for shape in _occupied(table):
            shape.dirty = 1
            Shape.dispatch_update(shape, 999)
            self.assertEqual(shape.dirty, 0)
            shape.dirty = 1
            Shape.dispatch_draw(shape)
            self.assertEqual(shape.dirty, 0)

    def test_compose_does_not_register_an_app_tag(self) -> None:
        """Composition is idx wiring, not a library shape tag."""
        names = [c.__name__ for c in ContentShape.walk_registered()]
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
        tags = [int(c.enum_value) for c in ContentShape.walk_registered()]
        self.assertEqual(tags, [1, 2, 3, 4, 5, 6])
        union = [c.__name__ for c in Shape.walk_registered()]
        self.assertIn("XYShape", union)
        self.assertNotIn("TitleCompose", union)
        self.assertTrue(issubclass(XYShape, Shape))


if __name__ == "__main__":
    unittest.main()
