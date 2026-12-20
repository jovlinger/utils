"""Pure-Python tests for Target 1.5 typed recursive dirty(shape).

Leaf reads the dirty bit. Content composites recurse any via the 10-bit
slot table. Swap follows the selected child only. XY is own place bit OR
the one ContentShape child. dirty_c is assembled into C dirty()
(Shape_dirty_dispatch). ContentShape vs XYShape walk_for_dirty.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

import inspect
import unittest
from pathlib import Path
from typing import List

from shapes import (
    BitMapShape,
    ContentShape,
    L2RShape,
    RecolorShape,
    Shape,
    SwapShape,
    T2BShape,
    ViewportShape,
    XYShape,
    XYShapeBase,
)
from shapes.constants import TA_SWAP_MAX
from shapes.gen_c_methods import (
    bitmap_body_fixture,
    body_fixture,
    l2r_body_fixture,
    recolor_body_fixture,
    render_dispatch,
    swap_body_fixture,
    t2b_body_fixture,
    xy_body_fixture,
)
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_encode
from shapes.pack66 import pack66_rgba


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


def _bitmap() -> BitMapShape:
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=2, h=2, pixels=[ink, ink, ink, ink])


class DirtyQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        Shape.clear_slots()

    def tearDown(self) -> None:
        Shape.clear_slots()

    def test_does_not_live_under_host_tests(self) -> None:
        self.assertTrue((_SPINME_DIR / "host" / "tests").is_dir())
        self.assertNotIn("/host/tests/", str(Path(__file__).resolve()))

    def test_leaf_reads_dirty_bit(self) -> None:
        bm: BitMapShape = bitmap_body_fixture()
        bm.dirty = 0
        self.assertEqual(bm.any_dirty(), 0)
        self.assertEqual(Shape.dispatch_dirty(bm), 0)
        bm.dirty = 1
        self.assertEqual(bm.any_dirty(), 1)
        self.assertEqual(ContentShape.dispatch_dirty(bm), 1)
        self.assertEqual(XYShape.dispatch_dirty(bm), 0)

    def test_dispatch_none_and_unknown_tag_are_zero(self) -> None:
        self.assertEqual(Shape.dispatch_dirty(None), 0)
        bm: BitMapShape = _bitmap()
        bm.dirty = 1
        bm.tag = 255
        self.assertEqual(Shape.dispatch_dirty(bm), 0)

    def test_l2r_recursive_any(self) -> None:
        a: BitMapShape = _bitmap()
        b: BitMapShape = _bitmap()
        a.dirty = 0
        b.dirty = 0
        Shape.bind_slot(1, a)
        Shape.bind_slot(2, b)
        words = shapepack_encode([1, 2], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=2)
        l2r.dirty = 0
        self.assertEqual(l2r.any_dirty(), 0)
        b.dirty = 1
        self.assertEqual(l2r.any_dirty(), 1)
        self.assertEqual(ContentShape.dispatch_dirty(l2r), 1)
        b.dirty = 0
        l2r.dirty = 1
        self.assertEqual(l2r.any_dirty(), 1)

    def test_viewport_recolor_follow_child(self) -> None:
        bm: BitMapShape = _bitmap()
        bm.dirty = 1
        Shape.bind_slot(1, bm)
        vp: ViewportShape = body_fixture()
        vp.dirty = 0
        vp.child_idx = 1
        self.assertEqual(vp.any_dirty(), 1)
        bm.dirty = 0
        self.assertEqual(vp.any_dirty(), 0)
        vp.dirty = 1
        self.assertEqual(vp.any_dirty(), 1)

        rc: RecolorShape = recolor_body_fixture()
        rc.dirty = 0
        rc.child_idx = 1
        bm.dirty = 1
        self.assertEqual(rc.any_dirty(), 1)

    def test_t2b_recursive_any(self) -> None:
        a: BitMapShape = _bitmap()
        b: BitMapShape = _bitmap()
        a.dirty = 0
        b.dirty = 1
        Shape.bind_slot(1, a)
        Shape.bind_slot(2, b)
        t2b: T2BShape = t2b_body_fixture()
        t2b.dirty = 0
        self.assertEqual(t2b.any_dirty(), 1)
        b.dirty = 0
        self.assertEqual(t2b.any_dirty(), 0)

    def test_swap_follows_selected_child_only(self) -> None:
        a: BitMapShape = _bitmap()
        b: BitMapShape = _bitmap()
        a.dirty = 0
        b.dirty = 1
        Shape.bind_slot(1, a)
        Shape.bind_slot(2, b)
        sw: SwapShape = swap_body_fixture()
        sw.dirty = 0
        sw.n = 2
        sw.active = 0
        idxs: List[int] = [0] * TA_SWAP_MAX
        idxs[0] = 1
        idxs[1] = 2
        sw.child_idx = idxs
        self.assertEqual(sw.any_dirty(), 0)
        sw.active = 1
        self.assertEqual(sw.any_dirty(), 1)
        b.dirty = 0
        sw.dirty = 1
        self.assertEqual(sw.any_dirty(), 1)

    def test_xy_place_bit_or_content_child(self) -> None:
        bm: BitMapShape = _bitmap()
        bm.dirty = 0
        Shape.bind_slot(1, bm)
        xy: XYShape = xy_body_fixture()
        xy.dirty = 0
        xy.child_idx = 1
        self.assertEqual(xy.any_dirty(), 0)
        self.assertEqual(ContentShape.dispatch_dirty(xy), 0)
        bm.dirty = 1
        self.assertEqual(xy.any_dirty(), 1)
        self.assertEqual(XYShape.dispatch_dirty(xy), 1)
        self.assertEqual(ContentShape.dispatch_dirty(xy), 0)
        bm.dirty = 0
        xy.dirty = 1
        self.assertEqual(xy.any_dirty(), 1)

    def test_content_dispatch_does_not_count_xy_as_child(self) -> None:
        xy: XYShape = xy_body_fixture()
        xy.dirty = 1
        Shape.bind_slot(2, xy)
        words = shapepack_encode([2], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=1)
        l2r.dirty = 0
        self.assertEqual(l2r.any_dirty(), 0)

    def test_nested_viewport_over_l2r(self) -> None:
        glyph: BitMapShape = _bitmap()
        glyph.dirty = 1
        Shape.bind_slot(1, glyph)
        words = shapepack_encode([1], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=1)
        l2r.dirty = 0
        Shape.bind_slot(5, l2r)
        vp: ViewportShape = ViewportShape(child_idx=5)
        vp.dirty = 0
        self.assertEqual(vp.any_dirty(), 1)
        glyph.dirty = 0
        self.assertEqual(vp.any_dirty(), 0)

    def test_python_any_dirty_signature_and_dirty_c_module(self) -> None:
        for cls in Shape.walk_registered():
            self.assertEqual(
                list(inspect.signature(cls.any_dirty).parameters),
                ["self"],
            )
            self.assertEqual(cls.dirty_c.__module__, "shapes.emitters_c")
            inst = cls()
            text: str = inst.dirty_c()
            self.assertIn(f"int {cls.c_dirty_name}(void *self)", text)
            self.assertNotIn(f"bool {cls.c_dirty_name}", text)

    def test_generated_dirty_dispatch_split_registries(self) -> None:
        text: str = render_dispatch()
        self.assertIn("int Shape_dirty_dispatch(void *self)", text)
        self.assertIn("int ContentShape_dirty_dispatch(void *self)", text)
        self.assertIn("int XYShape_dirty_dispatch(void *self)", text)
        self.assertIn("int ir_pack_any_dirty(const uint32_t *pack)", text)
        self.assertIn("return BitMapShape_dirty(self);", text)
        self.assertIn("return XYShape_dirty(self);", text)
        content: str = ContentShape.emit_dirty_dispatch_c()
        self.assertIn("int ContentShape_dirty_dispatch", content)
        self.assertNotIn("XYShape_dirty(self)", content)
        self.assertIn("L2RShape_dirty(self)", content)
        xy: str = XYShapeBase.emit_dirty_dispatch_c()
        self.assertIn("int XYShape_dirty_dispatch", xy)
        self.assertIn("XYShape_dirty(self)", xy)
        self.assertNotIn("L2RShape_dirty(self)", xy)
        self.assertIn("walk_for_dirty", text)

    def test_walk_for_dirty_matches_registered_split(self) -> None:
        self.assertEqual(
            ContentShape.walk_for_dirty(), ContentShape.walk_registered()
        )
        self.assertEqual(XYShape.walk_for_dirty(), XYShape.walk_registered())
        self.assertNotIn(XYShape, ContentShape.walk_for_dirty())

    def test_slot_table_bounds(self) -> None:
        bm: BitMapShape = _bitmap()
        with self.assertRaises(IndexError):
            Shape.bind_slot(-1, bm)
        with self.assertRaises(IndexError):
            Shape.bind_slot(1024, bm)
        Shape.bind_slot(0, bm)
        self.assertIs(Shape.slot_at(0), bm)
        self.assertIsNone(Shape.slot_at(1024))
        Shape.clear_slots()
        self.assertIsNone(Shape.slot_at(0))

    def test_makefile_runs_this_suite(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        self.assertIn("test_dirty.py", mk)


if __name__ == "__main__":
    unittest.main()
