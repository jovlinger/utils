"""Pure-Python tests for ViewportShape update/draw and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

import inspect
import unittest
from pathlib import Path

from shapes import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_VIEWPORT,
    Shape,
    ViewportMotion,
    ViewportShape,
)
from shapes.emitters_c import viewport_draw_c, viewport_update_c
from shapes.gen_c_methods import body_fixture, render_methods


class ViewportShapeExemplarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.vp = body_fixture()

    def test_enum_value_is_c_tag(self) -> None:
        self.assertEqual(ViewportShape.enum_value, TA_SHAPE_TAG_VIEWPORT)
        self.assertEqual(ViewportShape.enum_value, 3)
        self.assertEqual(self.vp.tag, ViewportShape.enum_value)

    def test_idx_table_invariants(self) -> None:
        self.assertEqual(TA_SHAPE_MAX, 1024)
        self.assertEqual(TA_SD_SLOTS, 1024)
        self.assertEqual(TA_SHAPE_MAX, TA_SD_SLOTS)

    def test_is_shape_subclass(self) -> None:
        self.assertTrue(issubclass(ViewportShape, Shape))
        self.assertIsInstance(self.vp, Shape)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(ViewportShape.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(ViewportShape.draw).parameters),
            ["self"],
        )

    def test_update_clears_dirty_when_quiet(self) -> None:
        self.vp.ox = 0
        self.vp.dirty = 1
        ret = self.vp.update(0)
        self.assertIsNone(ret)
        self.assertEqual(self.vp.dirty, 0)
        self.assertEqual(self.vp.ox, 0)

    def test_update_sets_dirty_when_ox_moves(self) -> None:
        self.vp.ox = 0
        self.vp.dirty = 0
        self.vp.update(140)
        self.assertEqual(self.vp.ox, 1)
        self.assertEqual(self.vp.dirty, 1)

    def test_update_does_not_return_bool(self) -> None:
        self.assertIsNone(self.vp.update(280))
        self.assertEqual(self.vp.ox, 2)
        self.assertEqual(self.vp.dirty, 1)

    def test_update_motion_none_stays_clean(self) -> None:
        self.vp.motion = ViewportMotion.NONE
        self.vp.dirty = 1
        self.vp.update(140)
        self.assertEqual(self.vp.dirty, 0)
        self.assertEqual(self.vp.ox, 0)

    def test_update_zero_millisperpix_stays_clean(self) -> None:
        self.vp.millisperpix = 0
        self.vp.dirty = 1
        self.vp.update(140)
        self.assertEqual(self.vp.dirty, 0)
        self.assertEqual(self.vp.ox, 0)

    def test_draw_clears_dirty_no_time_millis(self) -> None:
        self.vp.update(140)
        self.assertEqual(self.vp.dirty, 1)
        ret = self.vp.draw()
        self.assertIsNone(ret)
        self.assertEqual(self.vp.dirty, 0)
        self.assertEqual(self.vp.ox, 1)

    def test_struct_c_isomorphism(self) -> None:
        decl = self.vp.struct_c()
        self.assertIn("typedef struct ViewportShape_struct", decl)
        self.assertIn("} ViewportShape_struct;", decl)
        for field in (
            "uint8_t tag",
            "uint8_t dirty",
            "uint16_t w",
            "uint16_t h",
            "ta_pack66_t *pixels",
            "unsigned child_idx",
            "int16_t ox",
            "int16_t oy",
            "uint8_t motion",
            "uint32_t millisperpix",
        ):
            self.assertIn(field, decl)
        self.assertIn("ta_shape_viewport_t", decl)
        self.assertIn("Class.enum_value", decl)

    def test_emitters_loaded_from_separate_file(self) -> None:
        self.assertEqual(ViewportShape.update_c.__module__, "shapes.emitters_c")
        self.assertEqual(ViewportShape.draw_c.__module__, "shapes.emitters_c")
        self.assertIs(ViewportShape.update_c, viewport_update_c)
        self.assertIs(ViewportShape.draw_c, viewport_draw_c)
        self.assertIsNot(ViewportShape.update_c, Shape.update_c)

    def test_update_c_emits_void_dirty_field(self) -> None:
        c = self.vp.update_c()
        self.assertIsInstance(c, str)
        self.assertIn(
            "void ViewportShape_update(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool ViewportShape_update", c)
        self.assertNotIn("return true", c)
        self.assertNotIn("return false", c)
        self.assertIn("ViewportShape_struct *vp", c)
        self.assertIn("vp = (ViewportShape_struct *)self", c)
        self.assertIn("vp->dirty = 0", c)
        self.assertIn("vp->dirty = 1", c)
        self.assertIn("vp->motion", c)
        self.assertIn("vp->millisperpix", c)
        self.assertIn("VIEWPORT_MOTION_LEFT2RIGHT", c)
        self.assertIn("millisperpix=140", c)
        self.assertIn("motion=LEFT2RIGHT", c)
        self.assertIn("vp->ox = ox_new", c)
        self.assertIn("ViewportShape_enum_value", c)
        self.assertIn("Python ViewportShape.update", c)
        self.assertTrue(c.rstrip().endswith("}"))

    def test_draw_c_void_no_timemillis_clears_dirty(self) -> None:
        c = self.vp.draw_c()
        self.assertIn("void ViewportShape_draw(void *self)", c)
        self.assertNotIn("void ViewportShape_draw(void *self, uint32_t time_millis)", c)
        self.assertNotIn("bool ViewportShape_draw", c)
        self.assertIn("(ViewportShape_struct *)self", c)
        self.assertIn("vp->dirty = 0", c)
        self.assertIn("Bbox skip stub", c)
        self.assertIn("Python ViewportShape.draw", c)

    def test_generated_c_matches_emitters(self) -> None:
        gen_path = (
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "viewport_methods.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_methods())
        self.assertIn(self.vp.update_c().rstrip(), text)
        self.assertIn(self.vp.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("viewport_methods.gen.c", mk)
        self.assertIn("shapes-c-methods", mk)


if __name__ == "__main__":
    unittest.main()
