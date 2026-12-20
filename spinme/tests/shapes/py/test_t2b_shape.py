"""Pure-Python tests for T2BShape update/draw, size/ox, and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

import inspect
import struct
import unittest
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from shapes import (
    TA_SHAPE_TAG_BITMAP,
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_T2B,
    Shape,
    T2BShape,
)
from shapes.emitters_c import t2b_draw_c, t2b_update_c
from shapes.gen_c_methods import render_t2b_methods, t2b_body_fixture
from shapes.t2b import (
    TA_T2B_JUSTIFY_CENTER,
    TA_T2B_JUSTIFY_LEFT,
    TA_T2B_JUSTIFY_RIGHT,
    t2b_isqrt,
)


@dataclass
class _Child:
    tag: int
    w: int
    h: int


def _c_test_children() -> Dict[int, _Child]:
    """1:1 tests/shapes/c/test_shape_t2b.c bitmaps a/b/c at idxs 1/2/3."""
    return {
        1: _Child(tag=TA_SHAPE_TAG_BITMAP, w=10, h=8),
        2: _Child(tag=TA_SHAPE_TAG_BITMAP, w=5, h=12),
        3: _Child(tag=TA_SHAPE_TAG_BITMAP, w=3, h=4),
    }


class T2BShapeExemplarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.t2b = t2b_body_fixture()

    def test_enum_value_is_c_tag(self) -> None:
        self.assertEqual(T2BShape.enum_value, TA_SHAPE_TAG_T2B)
        self.assertEqual(T2BShape.enum_value, 5)
        self.assertEqual(self.t2b.tag, T2BShape.enum_value)

    def test_is_shape_subclass(self) -> None:
        self.assertTrue(issubclass(T2BShape, Shape))
        self.assertIsInstance(self.t2b, Shape)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(T2BShape.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(T2BShape.draw).parameters),
            ["self"],
        )

    def test_update_clears_dirty_static(self) -> None:
        self.t2b.dirty = 1
        self.assertIsNone(self.t2b.update(999))
        self.assertEqual(self.t2b.dirty, 0)
        self.assertEqual(self.t2b.w, 10)
        self.assertEqual(self.t2b.h, 27)
        self.assertEqual(self.t2b.n_items, 3)
        self.assertEqual(self.t2b.justify, TA_T2B_JUSTIFY_LEFT)

    def test_draw_clears_dirty(self) -> None:
        self.t2b.dirty = 1
        self.assertIsNone(self.t2b.draw())
        self.assertEqual(self.t2b.dirty, 0)

    def test_struct_c_isomorphism(self) -> None:
        decl = self.t2b.struct_c()
        self.assertIn("typedef struct T2BShape_struct", decl)
        self.assertIn("} T2BShape_struct;", decl)
        for field_name in (
            "uint8_t tag",
            "uint8_t dirty",
            "uint16_t w",
            "uint16_t h",
            "ta_pack66_t *pixels",
            "const uint32_t *pack",
            "const int8_t *kernings",
            "size_t n_items",
            "uint8_t justify",
            "uint16_t radius",
            "int16_t circle_cx",
            "int16_t circle_cy",
        ):
            self.assertIn(field_name, decl)
        self.assertIn("ta_shape_t2b_t", decl)
        self.assertIn("Class.enum_value", decl)

    def test_prefix_struct_pack(self) -> None:
        """tag+dirty+w+h prefix matches little-endian C layout before pointers."""
        blob = struct.pack("<BBHH", 5, 0, 10, 27)
        self.assertEqual(len(blob), 6)
        tag, dirty, w, h = struct.unpack("<BBHH", blob)
        self.assertEqual((tag, dirty, w, h), (5, 0, 10, 27))

    def test_justify_radius_circle_pack(self) -> None:
        """justify + radius + circle_cx/cy pack as C tail after n_items."""
        blob = struct.pack(
            "<BHhh",
            self.t2b.justify,
            self.t2b.radius,
            self.t2b.circle_cx,
            self.t2b.circle_cy,
        )
        justify, radius, cx, cy = struct.unpack("<BHhh", blob)
        self.assertEqual((justify, radius, cx, cy), (0, 0, 0, 0))

    def test_emitters_loaded_from_separate_file(self) -> None:
        self.assertEqual(T2BShape.update_c.__module__, "shapes.emitters_c")
        self.assertEqual(T2BShape.draw_c.__module__, "shapes.emitters_c")
        self.assertIs(T2BShape.update_c, t2b_update_c)
        self.assertIs(T2BShape.draw_c, t2b_draw_c)
        self.assertIsNot(T2BShape.update_c, Shape.update_c)

    def test_update_c_emits_void_dirty_field(self) -> None:
        c = self.t2b.update_c()
        self.assertIn(
            "void T2BShape_update(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool T2BShape_update", c)
        self.assertIn("t2b->dirty = 0", c)
        self.assertIn("w=10", c)
        self.assertIn("h=27", c)
        self.assertIn("n_items=3", c)
        self.assertIn("justify=0", c)
        self.assertIn("T2BShape_enum_value", c)
        self.assertIn("Python T2BShape.update", c)

    def test_draw_c_void_clears_dirty(self) -> None:
        c = self.t2b.draw_c()
        self.assertIn("void T2BShape_draw(void *self)", c)
        self.assertNotIn(
            "void T2BShape_draw(void *self, uint32_t time_millis)", c
        )
        self.assertIn("(T2BShape_struct *)self", c)
        self.assertIn("t2b->dirty = 0", c)
        self.assertIn("Bbox skip stub", c)
        self.assertIn("ta_shape_t2b_compute_size", c)

    def test_generated_c_matches_emitters(self) -> None:
        gen_path = (
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "t2b_methods.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_t2b_methods())
        self.assertIn(self.t2b.update_c().rstrip(), text)
        self.assertIn(self.t2b.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("t2b_methods.gen.c", mk)
        self.assertIn("shapes/t2b.py", mk)


class T2BSizeOxMirrorTests(unittest.TestCase):
    """1:1 with tests/shapes/c/test_shape_t2b.c CHECKs (Python only)."""

    def test_isqrt(self) -> None:
        self.assertEqual(t2b_isqrt(0), 0)
        self.assertEqual(t2b_isqrt(1), 1)
        self.assertEqual(t2b_isqrt(144), 12)
        self.assertEqual(t2b_isqrt(2), 1)

    def test_compute_size_matches_c_fixture(self) -> None:
        t2b = t2b_body_fixture()
        t2b.w = 0
        t2b.h = 0
        self.assertEqual(t2b.compute_size(_c_test_children()), 0)
        # w = max(10,5,3)=10; h = 8+2 + 12+1 + 4+0 = 27
        self.assertEqual(t2b.w, 10)
        self.assertEqual(t2b.h, 27)

    def test_child_ox_no_radius(self) -> None:
        t2b = t2b_body_fixture()
        t2b.w = 20
        t2b.radius = 0
        t2b.justify = TA_T2B_JUSTIFY_LEFT
        self.assertEqual(t2b.child_ox(0, 0, 10), 0)
        t2b.justify = TA_T2B_JUSTIFY_RIGHT
        self.assertEqual(t2b.child_ox(0, 0, 10), 10)
        t2b.justify = TA_T2B_JUSTIFY_CENTER
        self.assertEqual(t2b.child_ox(0, 0, 10), 5)

    def test_child_ox_circle_edge(self) -> None:
        t2b = t2b_body_fixture()
        t2b.radius = 100
        t2b.circle_cx = 100
        t2b.circle_cy = 100
        t2b.w = 200
        t2b.justify = TA_T2B_JUSTIFY_LEFT
        self.assertEqual(t2b.child_ox(0, 100, 10), 0)
        t2b.justify = TA_T2B_JUSTIFY_RIGHT
        self.assertEqual(t2b.child_ox(0, 100, 10), 190)

    def test_compute_size_missing_child_fails(self) -> None:
        t2b = t2b_body_fixture()
        self.assertEqual(t2b.compute_size({}), -1)

    def test_compute_size_bad_tag_fails(self) -> None:
        t2b = t2b_body_fixture()
        table = _c_test_children()
        table[2] = _Child(tag=99, w=5, h=12)
        self.assertEqual(t2b.compute_size(table), -1)

    def test_compute_size_accepts_l2r_child(self) -> None:
        t2b = t2b_body_fixture()
        table = _c_test_children()
        table[2] = _Child(tag=TA_SHAPE_TAG_L2R, w=5, h=12)
        self.assertEqual(t2b.compute_size(table), 0)
        self.assertEqual((t2b.w, t2b.h), (10, 27))


if __name__ == "__main__":
    unittest.main()
