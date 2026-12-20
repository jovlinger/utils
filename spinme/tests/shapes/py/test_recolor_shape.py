"""Pure-Python tests for RecolorShape update/draw, bake, and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

import inspect
import struct
import unittest
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from shapes import (
    TA_SHAPE_TAG_RECOLOR,
    RecolorShape,
    Shape,
)
from shapes.emitters_c import recolor_draw_c, recolor_update_c
from shapes.gen_c_methods import recolor_body_fixture, render_recolor_methods
from shapes.pack66 import TA_PACK66_TRANSPARENT, pack66_rgba, unpack66


@dataclass
class _Child:
    w: int
    h: int
    pixels: Optional[List[int]]


def _c_test_child() -> _Child:
    """1:1 tests/shapes/c/test_shape_recolor.c child_px[4]."""
    return _Child(
        w=2,
        h=2,
        pixels=[
            pack66_rgba(0x3F, 0x3F, 0x3F, 1),  # white soft
            pack66_rgba(0x3F, 0x3F, 0x3F, 3),  # white solid
            TA_PACK66_TRANSPARENT,
            pack66_rgba(0x10, 0x20, 0x30, 3),  # other RGB
        ],
    )


class RecolorShapeExemplarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rc = recolor_body_fixture()

    def test_enum_value_is_c_tag(self) -> None:
        self.assertEqual(RecolorShape.enum_value, TA_SHAPE_TAG_RECOLOR)
        self.assertEqual(RecolorShape.enum_value, 6)
        self.assertEqual(self.rc.tag, RecolorShape.enum_value)

    def test_is_shape_subclass(self) -> None:
        self.assertTrue(issubclass(RecolorShape, Shape))
        self.assertIsInstance(self.rc, Shape)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(RecolorShape.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(RecolorShape.draw).parameters),
            ["self"],
        )

    def test_update_clears_dirty_static(self) -> None:
        self.rc.dirty = 1
        self.assertIsNone(self.rc.update(999))
        self.assertEqual(self.rc.dirty, 0)
        self.assertEqual(self.rc.w, 2)
        self.assertEqual(self.rc.h, 2)
        self.assertEqual(self.rc.child_idx, 1)
        self.assertEqual(
            (self.rc.from_r6, self.rc.from_g6, self.rc.from_b6),
            (0x3F, 0x3F, 0x3F),
        )
        self.assertEqual(
            (self.rc.to_r6, self.rc.to_g6, self.rc.to_b6),
            (0x3F, 0, 0),
        )

    def test_draw_clears_dirty(self) -> None:
        self.rc.dirty = 1
        self.assertIsNone(self.rc.draw())
        self.assertEqual(self.rc.dirty, 0)

    def test_struct_c_isomorphism(self) -> None:
        decl = self.rc.struct_c()
        self.assertIn("typedef struct RecolorShape_struct", decl)
        self.assertIn("} RecolorShape_struct;", decl)
        for field in (
            "uint8_t tag",
            "uint8_t dirty",
            "uint16_t w",
            "uint16_t h",
            "ta_pack66_t *pixels",
            "unsigned child_idx",
            "uint8_t from_r6",
            "uint8_t from_g6",
            "uint8_t from_b6",
            "uint8_t to_r6",
            "uint8_t to_g6",
            "uint8_t to_b6",
        ):
            self.assertIn(field, decl)
        self.assertIn("ta_shape_recolor_t", decl)
        self.assertIn("Class.enum_value", decl)

    def test_prefix_struct_pack(self) -> None:
        """tag+dirty+w+h prefix matches little-endian C layout before pointers."""
        blob = struct.pack("<BBHH", 6, 0, 2, 2)
        self.assertEqual(len(blob), 6)
        tag, dirty, w, h = struct.unpack("<BBHH", blob)
        self.assertEqual((tag, dirty, w, h), (6, 0, 2, 2))

    def test_from_to_bytes_pack(self) -> None:
        """from/to r6g6b6 pack as six uint8_t after child_idx (C layout tail)."""
        blob = struct.pack(
            "6B",
            self.rc.from_r6,
            self.rc.from_g6,
            self.rc.from_b6,
            self.rc.to_r6,
            self.rc.to_g6,
            self.rc.to_b6,
        )
        self.assertEqual(blob, bytes([0x3F, 0x3F, 0x3F, 0x3F, 0, 0]))

    def test_emitters_loaded_from_separate_file(self) -> None:
        self.assertEqual(RecolorShape.update_c.__module__, "shapes.emitters_c")
        self.assertEqual(RecolorShape.draw_c.__module__, "shapes.emitters_c")
        self.assertIs(RecolorShape.update_c, recolor_update_c)
        self.assertIs(RecolorShape.draw_c, recolor_draw_c)
        self.assertIsNot(RecolorShape.update_c, Shape.update_c)

    def test_update_c_emits_void_dirty_field(self) -> None:
        c = self.rc.update_c()
        self.assertIn(
            "void RecolorShape_update(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool RecolorShape_update", c)
        self.assertIn("rc->dirty = 0", c)
        self.assertIn("w=2", c)
        self.assertIn("h=2", c)
        self.assertIn("child_idx=1", c)
        self.assertIn("from=(63,63,63)", c)
        self.assertIn("to=(63,0,0)", c)
        self.assertIn("RecolorShape_enum_value", c)
        self.assertIn("Python RecolorShape.update", c)

    def test_draw_c_void_clears_dirty(self) -> None:
        c = self.rc.draw_c()
        self.assertIn("void RecolorShape_draw(void *self)", c)
        self.assertNotIn(
            "void RecolorShape_draw(void *self, uint32_t time_millis)", c
        )
        self.assertIn("(RecolorShape_struct *)self", c)
        self.assertIn("rc->dirty = 0", c)
        self.assertIn("Bbox skip stub", c)
        self.assertIn("ta_shape_recolor_bake", c)

    def test_generated_c_matches_emitters(self) -> None:
        gen_path = (
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "recolor_methods.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_recolor_methods())
        self.assertIn(self.rc.update_c().rstrip(), text)
        self.assertIn(self.rc.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("recolor_methods.gen.c", mk)
        self.assertIn("shapes/recolor.py", mk)


class RecolorBakeMirrorTests(unittest.TestCase):
    """1:1 with tests/shapes/c/test_shape_recolor.c CHECKs (Python only)."""

    def test_bake_white_to_red_preserves_a2(self) -> None:
        rc = recolor_body_fixture()
        table: Dict[int, _Child] = {1: _c_test_child()}
        self.assertEqual(rc.bake(table), 0)
        self.assertEqual((rc.w, rc.h), (2, 2))
        assert rc.pixels is not None
        self.assertEqual(unpack66(rc.pixels[0]), (0x3F, 0, 0, 1))
        self.assertEqual(unpack66(rc.pixels[1]), (0x3F, 0, 0, 3))
        self.assertEqual(rc.pixels[2], TA_PACK66_TRANSPARENT)
        self.assertEqual(unpack66(rc.pixels[3]), (0x10, 0x20, 0x30, 3))

    def test_bake_yellowish_mid_grey(self) -> None:
        rc = recolor_body_fixture()
        rc.to_r6 = 30
        rc.to_g6 = 40
        rc.to_b6 = 50
        self.assertEqual(rc.bake({1: _c_test_child()}), 0)
        assert rc.pixels is not None
        self.assertEqual(unpack66(rc.pixels[0]), (30, 40, 50, 1))

    def test_bake_masks_from_to_to_6_bits(self) -> None:
        rc = recolor_body_fixture()
        rc.from_r6 = 0x3F | 0x40
        rc.from_g6 = 0x3F | 0x80
        rc.from_b6 = 0x3F | 0xC0
        rc.to_r6 = 10 | 0x40
        rc.to_g6 = 20 | 0x80
        rc.to_b6 = 30 | 0xC0
        self.assertEqual(rc.bake({1: _c_test_child()}), 0)
        assert rc.pixels is not None
        self.assertEqual(unpack66(rc.pixels[0]), (10, 20, 30, 1))

    def test_bake_missing_child_fails(self) -> None:
        rc = recolor_body_fixture()
        self.assertEqual(rc.bake({}), -1)

    def test_bake_null_pixels_fails(self) -> None:
        rc = recolor_body_fixture()
        rc.pixels = None
        self.assertEqual(rc.bake({1: _c_test_child()}), -1)

    def test_bake_child_no_pixels_fails(self) -> None:
        rc = recolor_body_fixture()
        self.assertEqual(rc.bake({1: _Child(w=2, h=2, pixels=None)}), -1)


if __name__ == "__main__":
    unittest.main()
