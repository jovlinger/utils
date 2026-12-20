"""Pure-Python tests for ContentShape vs XYShape type hierarchy.

Happy path: L2R rejects XY; XY accepts ContentShape child; ContentShape
register vs XY register. Also Viewport/T2B/Recolor/Swap reject XY, and
generated C tag-reject helper.

Does not touch spinme/host/tests (frozen C/golden regression gate).
Does not swap DRAW_CORE onto IR.
"""

from __future__ import annotations

import inspect
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import List, Type

from shapes import (
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_XY,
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
    require_content_child,
)
from shapes.gen_c_methods import (
    render_dispatch,
    render_xy_methods,
    xy_body_fixture,
)
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_encode
from shapes.pack66 import pack66_rgba


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


def _bitmap(idx_note: int = 0) -> BitMapShape:
    _ = idx_note
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=2, h=2, pixels=[ink, ink, ink, ink])


class ContentVsXYHierarchyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bm: BitMapShape = _bitmap()
        self.xy: XYShape = xy_body_fixture()

    def test_does_not_live_under_host_tests(self) -> None:
        self.assertTrue((_SPINME_DIR / "host" / "tests").is_dir())
        self.assertNotIn("/host/tests/", str(Path(__file__).resolve()))

    def test_enum_value_is_ir_xy_tag_not_sd_xy(self) -> None:
        self.assertEqual(XYShape.enum_value, TA_SHAPE_TAG_XY)
        self.assertEqual(TA_SHAPE_TAG_XY, 7)
        self.assertNotEqual(TA_SHAPE_TAG_XY, 3)
        self.assertEqual(self.xy.tag, TA_SHAPE_TAG_XY)

    def test_isinstance_split(self) -> None:
        self.assertIsInstance(self.bm, ContentShape)
        self.assertIsInstance(self.bm, Shape)
        self.assertNotIsInstance(self.bm, XYShape)
        self.assertIsInstance(self.xy, Shape)
        self.assertIsInstance(self.xy, XYShapeBase)
        self.assertIsInstance(self.xy, XYShape)
        self.assertNotIsInstance(self.xy, ContentShape)
        self.assertTrue(issubclass(L2RShape, ContentShape))
        self.assertTrue(issubclass(ViewportShape, ContentShape))
        self.assertTrue(issubclass(T2BShape, ContentShape))
        self.assertTrue(issubclass(RecolorShape, ContentShape))
        self.assertTrue(issubclass(SwapShape, ContentShape))
        self.assertFalse(issubclass(XYShape, ContentShape))

    def test_content_register_vs_xy_register(self) -> None:
        content: List[Type[Shape]] = ContentShape.walk_registered()
        xy_leaves: List[Type[Shape]] = XYShape.walk_registered()
        union: List[Type[Shape]] = Shape.walk_registered()
        self.assertEqual(
            [c.__name__ for c in content],
            [
                "BitMapShape",
                "L2RShape",
                "ViewportShape",
                "SwapShape",
                "T2BShape",
                "RecolorShape",
            ],
        )
        self.assertEqual([c.__name__ for c in xy_leaves], ["XYShape"])
        self.assertIn(XYShape, union)
        self.assertNotIn(XYShape, content)
        self.assertNotIn(L2RShape, xy_leaves)
        self.assertEqual(content, ContentShape.walk_for_dirty())
        self.assertEqual(xy_leaves, XYShape.walk_for_dirty())
        self.assertNotEqual(content, union)

    def test_l2r_rejects_xy(self) -> None:
        words = shapepack_encode([1, 2], TA_PACK_TAG_3x10, 8)
        self.assertIsNotNone(words)
        l2r = L2RShape(pack=words, n_items=2)
        table = {1: self.bm, 2: self.xy}
        with self.assertRaises(TypeError) as ctx:
            l2r.check_content_children(table)
        self.assertIn("XYShape", str(ctx.exception))
        self.assertIn("L2R", str(ctx.exception))
        with self.assertRaises(TypeError):
            l2r.compute_size(table)

    def test_l2r_accepts_contentshape(self) -> None:
        other = _bitmap()
        words = shapepack_encode([1, 2], TA_PACK_TAG_3x10, 8)
        l2r = L2RShape(pack=words, kernings=[0, 0], n_items=2)
        table = {1: self.bm, 2: other}
        l2r.check_content_children(table)
        self.assertEqual(l2r.compute_size(table), 0)
        self.assertEqual(l2r.w, 4)
        self.assertEqual(l2r.h, 2)

    def test_xy_accepts_contentshape_child(self) -> None:
        self.xy.set_content_child(self.bm, 1)
        self.assertEqual(self.xy.child_idx, 1)
        require_content_child(self.bm, "XYShape")

    def test_xy_rejects_xy_child(self) -> None:
        nested = XYShape(x=0, y=0, child_idx=0)
        with self.assertRaises(TypeError) as ctx:
            self.xy.set_content_child(nested, 9)  # type: ignore[arg-type]
        self.assertIn("ContentShape", str(ctx.exception))

    def test_viewport_t2b_recolor_swap_reject_xy(self) -> None:
        table = {1: self.xy}
        vp = ViewportShape(child_idx=1)
        with self.assertRaises(TypeError):
            vp.check_content_child(table)
        with self.assertRaises(TypeError):
            vp.set_content_child(self.xy, 1)  # type: ignore[arg-type]

        words = shapepack_encode([1], TA_PACK_TAG_3x10, 8)
        t2b = T2BShape(pack=words, n_items=1)
        with self.assertRaises(TypeError):
            t2b.check_content_children(table)

        rc = RecolorShape(child_idx=1, pixels=[0, 0, 0, 0])
        with self.assertRaises(TypeError):
            rc.check_content_child(table)

        sw = SwapShape(n=1, active=0, child_idx=[1] + [0] * 7)
        with self.assertRaises(TypeError):
            sw.check_content_children(table)

    def test_content_dispatch_does_not_draw_xy(self) -> None:
        self.xy.dirty = 1
        ContentShape.dispatch_update(self.xy, 0)
        self.assertEqual(self.xy.dirty, 1)
        ContentShape.dispatch_draw(self.xy)
        self.assertEqual(self.xy.dirty, 1)
        XYShape.dispatch_update(self.xy, 0)
        self.assertEqual(self.xy.dirty, 0)
        self.xy.dirty = 1
        XYShape.dispatch_draw(self.xy)
        self.assertEqual(self.xy.dirty, 0)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(XYShape.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(XYShape.draw).parameters),
            ["self"],
        )
        self.xy.dirty = 1
        self.assertIsNone(self.xy.update(0))
        self.assertEqual(self.xy.dirty, 0)
        self.xy.dirty = 1
        self.assertIsNone(self.xy.draw())
        self.assertEqual(self.xy.dirty, 0)

    def test_share_child_pixmap_stub(self) -> None:
        self.xy.share_child_pixmap = 1
        self.xy.set_content_child(self.bm, 1)
        self.assertIs(self.xy.pixels, self.bm.pixels)
        self.assertEqual(self.xy.w, self.bm.w)
        self.assertEqual(self.xy.h, self.bm.h)

    def test_generated_c_reject_helper_and_split_dispatch(self) -> None:
        text: str = render_dispatch()
        self.assertIn("int ir_content_reject_xy_tag(uint8_t child_tag)", text)
        self.assertIn("int ir_tag_is_content(uint8_t tag)", text)
        self.assertIn("void ir_content_assert_child_tag(uint8_t child_tag)", text)
        self.assertIn("TA_SHAPE_TAG_XY", text)
        self.assertIn("XYShape cannot nest in content composite", text)
        self.assertIn("void ContentShape_update_dispatch", text)
        self.assertIn("void ContentShape_draw_dispatch", text)
        self.assertIn("void XYShape_update_dispatch", text)
        self.assertIn("void XYShape_draw_dispatch", text)
        self.assertIn("/* 7 */\n    case XYShape_enum_value:", text)
        self.assertIn("walk_for_dirty", text)
        content_update = ContentShape.emit_update_dispatch_c()
        self.assertIn("void ContentShape_update_dispatch", content_update)
        self.assertNotIn("XYShape_update(self, time_millis)", content_update)
        self.assertIn("L2RShape_update(self, time_millis)", content_update)
        xy_update = XYShapeBase.emit_update_dispatch_c()
        self.assertIn("void XYShape_update_dispatch", xy_update)
        self.assertIn("XYShape_update(self, time_millis)", xy_update)
        self.assertNotIn("L2RShape_update(self, time_millis)", xy_update)

    def test_generated_xy_methods_match_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "xy_methods.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_xy_methods())
        self.assertIn(self.xy.update_c().rstrip(), text)
        self.assertIn(self.xy.draw_c().rstrip(), text)
        self.assertIn(self.xy.dirty_c().rstrip(), text)
        self.assertIn("share_child_pixmap", text)
        self.assertIn("not TA_SD_TAG_XY=3", text)

    def test_generated_dispatch_file_matches_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "dispatch.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_dispatch())

    def test_xy_methods_and_dispatch_compile(self) -> None:
        files = [
            _SHAPES_DIR / "generated" / "xy_methods.gen.c",
            _SHAPES_DIR / "generated" / "dispatch.gen.c",
        ]
        with tempfile.TemporaryDirectory() as td:
            for src in files:
                out = Path(td) / (src.name + ".o")
                r = subprocess.run(
                    [
                        "cc",
                        "-c",
                        "-std=c11",
                        "-Wall",
                        "-Werror",
                        "-I",
                        str(_SHAPES_DIR / "lib"),
                        str(src),
                        "-o",
                        str(out),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(r.returncode, 0, f"{src.name}: {r.stderr}")

    def test_makefile_runs_this_suite(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        self.assertIn("test_xy_shape.py", mk)
        self.assertIn("xy_methods.gen.c", mk)
        self.assertIn("shapes/xy.py", mk)
        host_mk: str = (_SPINME_DIR / "host" / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("xy_methods.gen.c", host_mk)
        self.assertIn("DRAW_CORE := $(DRAW_CORE) $(IR_LINK)", host_mk)

    def test_l2r_tag_unchanged(self) -> None:
        self.assertEqual(L2RShape.enum_value, TA_SHAPE_TAG_L2R)
        self.assertEqual(TA_SHAPE_TAG_L2R, 2)


if __name__ == "__main__":
    unittest.main()
