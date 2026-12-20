"""Pure-Python tests for Target paint assembly 2a / 2b.

2a: ContentShape local pixmap bake; stay dirty; no glass.
2b: only XYShape roots write the screen; then clear dirty.
Swap 2a follows the selected child. Quiet trees skip bake and screen.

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
from shapes.paint import paint, paint_one


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


def _bitmap() -> BitMapShape:
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=2, h=2, pixels=[ink, ink, ink, ink])


def _hits(shape: Shape) -> int:
    return int(getattr(shape, "local_bake_hits", 0))


def _screen(shape: Shape) -> int:
    return int(getattr(shape, "screen_hits", 0))


class PaintAssemblyTests(unittest.TestCase):
    def setUp(self) -> None:
        Shape.clear_slots()

    def tearDown(self) -> None:
        Shape.clear_slots()

    def test_does_not_live_under_host_tests(self) -> None:
        self.assertTrue((_SPINME_DIR / "host" / "tests").is_dir())
        self.assertNotIn("/host/tests/", str(Path(__file__).resolve()))

    def test_2a_leaf_bakes_and_stays_dirty(self) -> None:
        bm: BitMapShape = bitmap_body_fixture()
        bm.dirty = 1
        ContentShape.dispatch_paint_local(bm)
        self.assertEqual(_hits(bm), 1)
        self.assertEqual(bm.dirty, 1)
        ContentShape.dispatch_paint_screen(bm, [])
        self.assertEqual(_screen(bm), 0)
        bm.clear_dirty()
        self.assertEqual(bm.dirty, 0)

    def test_2a_skip_if_not_any_dirty(self) -> None:
        bm: BitMapShape = _bitmap()
        bm.dirty = 0
        ContentShape.dispatch_paint_local(bm)
        self.assertEqual(_hits(bm), 0)

    def test_content_paint_screen_is_noop(self) -> None:
        bm: BitMapShape = _bitmap()
        bm.dirty = 1
        pushes: List[tuple[int, int, int, int, int]] = []
        Shape.dispatch_paint_screen(bm, pushes)
        self.assertEqual(pushes, [])
        self.assertEqual(_screen(bm), 0)

    def test_l2r_2a_recurses_then_bakes_stays_dirty(self) -> None:
        a: BitMapShape = _bitmap()
        b: BitMapShape = _bitmap()
        a.dirty = 0
        b.dirty = 1
        Shape.bind_slot(1, a)
        Shape.bind_slot(2, b)
        words = shapepack_encode([1, 2], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=2)
        l2r.dirty = 0
        ContentShape.dispatch_paint_local(l2r)
        self.assertEqual(_hits(a), 0)
        self.assertEqual(_hits(b), 1)
        self.assertEqual(_hits(l2r), 1)
        self.assertEqual(b.dirty, 1)
        self.assertEqual(l2r.dirty, 0)
        self.assertEqual(l2r.any_dirty(), 1)

    def test_viewport_recolor_2a_follow_child(self) -> None:
        bm: BitMapShape = _bitmap()
        bm.dirty = 1
        Shape.bind_slot(1, bm)
        vp: ViewportShape = body_fixture()
        vp.dirty = 0
        vp.child_idx = 1
        ContentShape.dispatch_paint_local(vp)
        self.assertEqual(_hits(bm), 1)
        self.assertEqual(_hits(vp), 1)
        self.assertEqual(bm.dirty, 1)

        rc: RecolorShape = recolor_body_fixture()
        rc.dirty = 0
        rc.child_idx = 1
        ContentShape.dispatch_paint_local(rc)
        self.assertEqual(_hits(bm), 2)
        self.assertEqual(_hits(rc), 1)
        self.assertEqual(bm.dirty, 1)

    def test_t2b_2a_recursive(self) -> None:
        a: BitMapShape = _bitmap()
        b: BitMapShape = _bitmap()
        a.dirty = 0
        b.dirty = 1
        Shape.bind_slot(1, a)
        Shape.bind_slot(2, b)
        t2b: T2BShape = t2b_body_fixture()
        t2b.dirty = 0
        ContentShape.dispatch_paint_local(t2b)
        self.assertEqual(_hits(a), 0)
        self.assertEqual(_hits(b), 1)
        self.assertEqual(_hits(t2b), 1)

    def test_swap_2a_follows_selected_child_only(self) -> None:
        a: BitMapShape = _bitmap()
        b: BitMapShape = _bitmap()
        a.dirty = 1
        b.dirty = 1
        Shape.bind_slot(1, a)
        Shape.bind_slot(2, b)
        sw: SwapShape = swap_body_fixture()
        sw.dirty = 0
        sw.n = 2
        sw.active = 1
        idxs: List[int] = [0] * TA_SWAP_MAX
        idxs[0] = 1
        idxs[1] = 2
        sw.child_idx = idxs
        ContentShape.dispatch_paint_local(sw)
        self.assertEqual(_hits(a), 0)
        self.assertEqual(_hits(b), 1)
        self.assertEqual(_hits(sw), 1)
        self.assertEqual(a.dirty, 1)
        self.assertEqual(b.dirty, 1)

    def test_xy_2b_only_writes_screen_then_clear(self) -> None:
        bm: BitMapShape = _bitmap()
        bm.dirty = 1
        Shape.bind_slot(1, bm)
        xy: XYShape = xy_body_fixture()
        xy.dirty = 0
        xy.child_idx = 1
        xy.x = 24
        xy.y = 96
        xy.w = 312
        xy.h = 24
        pushes = paint_one(xy)
        self.assertEqual(_hits(bm), 1)
        self.assertEqual(_screen(xy), 1)
        self.assertEqual(pushes, [(24, 96, 312, 24, 1)])
        self.assertEqual(bm.dirty, 0)
        self.assertEqual(xy.dirty, 0)
        self.assertEqual(xy.any_dirty(), 0)

    def test_xy_quiet_skips_bake_and_screen(self) -> None:
        bm: BitMapShape = _bitmap()
        bm.dirty = 0
        Shape.bind_slot(1, bm)
        xy: XYShape = xy_body_fixture()
        xy.dirty = 0
        xy.child_idx = 1
        pushes = paint((xy,))
        self.assertEqual(_hits(bm), 0)
        self.assertEqual(_screen(xy), 0)
        self.assertEqual(pushes, [])

    def test_content_dispatch_does_not_screen_xy(self) -> None:
        xy: XYShape = xy_body_fixture()
        xy.dirty = 1
        pushes: List[tuple[int, int, int, int, int]] = []
        ContentShape.dispatch_paint_screen(xy, pushes)
        self.assertEqual(pushes, [])
        self.assertEqual(_screen(xy), 0)
        XYShape.dispatch_paint_screen(xy, pushes)
        self.assertEqual(len(pushes), 1)
        self.assertEqual(_screen(xy), 1)

    def test_nested_viewport_over_l2r_then_xy_paint(self) -> None:
        glyph: BitMapShape = _bitmap()
        glyph.dirty = 1
        Shape.bind_slot(1, glyph)
        words = shapepack_encode([1], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=1)
        l2r.dirty = 0
        Shape.bind_slot(5, l2r)
        vp: ViewportShape = ViewportShape(child_idx=5)
        vp.dirty = 0
        Shape.bind_slot(6, vp)
        xy: XYShape = XYShape(x=8, y=16, w=40, h=12, child_idx=6)
        xy.dirty = 0
        pushes = paint_one(xy)
        self.assertEqual(_hits(glyph), 1)
        self.assertEqual(_hits(l2r), 1)
        self.assertEqual(_hits(vp), 1)
        self.assertEqual(pushes, [(8, 16, 40, 12, 6)])
        self.assertEqual(glyph.dirty, 0)
        self.assertEqual(l2r.dirty, 0)
        self.assertEqual(vp.dirty, 0)
        self.assertEqual(xy.dirty, 0)

    def test_legacy_draw_still_clears_dirty(self) -> None:
        bm: BitMapShape = _bitmap()
        bm.dirty = 1
        bm.draw()
        self.assertEqual(bm.dirty, 0)
        self.assertEqual(_hits(bm), 0)

    def test_swap_clear_leaves_idle_child_dirty(self) -> None:
        a: BitMapShape = _bitmap()
        b: BitMapShape = _bitmap()
        a.dirty = 1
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
        Shape.bind_slot(3, sw)
        xy: XYShape = XYShape(child_idx=3)
        paint_one(xy)
        self.assertEqual(a.dirty, 0)
        self.assertEqual(b.dirty, 1)
        self.assertEqual(sw.dirty, 0)

    def test_python_paint_signatures_and_emitters_module(self) -> None:
        for cls in Shape.walk_registered():
            self.assertEqual(
                list(inspect.signature(cls.paint_local).parameters),
                ["self"],
            )
            self.assertEqual(
                list(inspect.signature(cls.clear_dirty).parameters),
                ["self"],
            )
            self.assertEqual(cls.paint_local_c.__module__, "shapes.emitters_c")
            self.assertEqual(cls.paint_screen_c.__module__, "shapes.emitters_c")
            self.assertEqual(cls.clear_dirty_c.__module__, "shapes.emitters_c")
            inst = cls()
            self.assertIn(
                f"void {cls.c_paint_local_name}(void *self)",
                inst.paint_local_c(),
            )
            self.assertIn(
                f"void {cls.c_paint_screen_name}(void *self)",
                inst.paint_screen_c(),
            )
            self.assertIn(
                f"void {cls.c_clear_dirty_name}(void *self)",
                inst.clear_dirty_c(),
            )
            self.assertNotIn("dirty = 0", inst.paint_local_c())

    def test_generated_paint_dispatch_split_registries(self) -> None:
        text: str = render_dispatch()
        self.assertIn("void Shape_paint_local_dispatch(void *self)", text)
        self.assertIn("void ContentShape_paint_local_dispatch(void *self)", text)
        self.assertIn("void XYShape_paint_local_dispatch(void *self)", text)
        self.assertIn("void XYShape_paint_screen_dispatch(void *self)", text)
        self.assertIn("void Shape_clear_dirty_dispatch(void *self)", text)
        self.assertIn("void ir_pack_paint_local(const uint32_t *pack)", text)
        self.assertIn("void ir_pack_clear_dirty(const uint32_t *pack)", text)
        self.assertIn("BitMapShape_paint_local(self);", text)
        self.assertIn("XYShape_paint_screen(self);", text)
        content: str = ContentShape.emit_paint_local_dispatch_c()
        self.assertNotIn("XYShape_paint_local(self)", content)
        self.assertIn("L2RShape_paint_local(self)", content)
        xy: str = XYShapeBase.emit_paint_screen_dispatch_c()
        self.assertIn("XYShape_paint_screen(self)", xy)
        self.assertNotIn("L2RShape_paint_screen(self)", xy)
        stay: str = l2r_body_fixture().paint_local_c()
        self.assertIn("stay dirty", stay)
        self.assertNotIn("p->dirty = 0", stay)

    def test_makefile_runs_this_suite(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        self.assertIn("test_paint.py", mk)


if __name__ == "__main__":
    unittest.main()
