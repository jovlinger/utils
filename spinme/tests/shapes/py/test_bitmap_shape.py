"""Pure-Python tests for BitMapShape update/draw and C emitters."""

from __future__ import annotations

import inspect
import unittest
from pathlib import Path

from shapes import (
    TA_SHAPE_TAG_BITMAP,
    BitMapShape,
    Shape,
)
from shapes.emitters_c import bitmap_draw_c, bitmap_update_c
from shapes.gen_c_methods import bitmap_body_fixture, render_bitmap_methods


class BitMapShapeExemplarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bm = bitmap_body_fixture()

    def test_enum_value_is_c_tag(self) -> None:
        self.assertEqual(BitMapShape.enum_value, TA_SHAPE_TAG_BITMAP)
        self.assertEqual(BitMapShape.enum_value, 1)
        self.assertEqual(self.bm.tag, BitMapShape.enum_value)

    def test_is_shape_subclass(self) -> None:
        self.assertTrue(issubclass(BitMapShape, Shape))
        self.assertIsInstance(self.bm, Shape)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(BitMapShape.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(BitMapShape.draw).parameters),
            ["self"],
        )

    def test_update_clears_dirty_static(self) -> None:
        self.bm.dirty = 1
        self.assertIsNone(self.bm.update(999))
        self.assertEqual(self.bm.dirty, 0)
        self.assertEqual(self.bm.w, 2)
        self.assertEqual(self.bm.h, 2)
        self.assertEqual(len(self.bm.pixels or []), 4)

    def test_draw_clears_dirty(self) -> None:
        self.bm.dirty = 1
        self.assertIsNone(self.bm.draw())
        self.assertEqual(self.bm.dirty, 0)

    def test_struct_c_isomorphism(self) -> None:
        decl = self.bm.struct_c()
        self.assertIn("typedef struct BitMapShape_struct", decl)
        self.assertIn("} BitMapShape_struct;", decl)
        for field in (
            "uint8_t tag",
            "uint8_t dirty",
            "uint16_t w",
            "uint16_t h",
            "ta_pack66_t *pixels",
        ):
            self.assertIn(field, decl)
        self.assertIn("ta_shape_bitmap_t", decl)
        self.assertIn("Class.enum_value", decl)

    def test_emitters_loaded_from_separate_file(self) -> None:
        self.assertEqual(BitMapShape.update_c.__module__, "shapes.emitters_c")
        self.assertEqual(BitMapShape.draw_c.__module__, "shapes.emitters_c")
        self.assertIs(BitMapShape.update_c, bitmap_update_c)
        self.assertIs(BitMapShape.draw_c, bitmap_draw_c)
        self.assertIsNot(BitMapShape.update_c, Shape.update_c)

    def test_update_c_emits_void_dirty_field(self) -> None:
        c = self.bm.update_c()
        self.assertIn(
            "void BitMapShape_update(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool BitMapShape_update", c)
        self.assertIn("bm->dirty = 0", c)
        self.assertIn("w=2", c)
        self.assertIn("h=2", c)
        self.assertIn("BitMapShape_enum_value", c)
        self.assertIn("Python BitMapShape.update", c)

    def test_draw_c_void_clears_dirty(self) -> None:
        c = self.bm.draw_c()
        self.assertIn("void BitMapShape_draw(void *self)", c)
        self.assertIn("(BitMapShape_struct *)self", c)
        self.assertIn("bm->dirty = 0", c)
        self.assertIn("Bbox skip stub", c)

    def test_generated_c_matches_emitters(self) -> None:
        gen_path = (
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "bitmap_methods.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_bitmap_methods())
        self.assertIn(self.bm.update_c().rstrip(), text)
        self.assertIn(self.bm.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("bitmap_methods.gen.c", mk)
        self.assertIn("shapes/bitmap.py", mk)


if __name__ == "__main__":
    unittest.main()