"""Pure-Python tests for the ViewportShape update_c exemplar.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

import unittest

from shapes import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_VIEWPORT,
    Shape,
    ViewportMotion,
    ViewportShape,
)


class ViewportShapeExemplarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.vp = ViewportShape(
            w=312,
            h=24,
            child_idx=1,
            motion=ViewportMotion.LEFT2RIGHT,
            millisperpix=140,
        )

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

    def test_update_c_emits_cast_field_reads_bool(self) -> None:
        c = self.vp.update_c()
        self.assertIsInstance(c, str)
        self.assertIn(
            "bool ViewportShape_update(uint32_t timemillis, void *shape)", c
        )
        self.assertIn("ViewportShape_struct *vp", c)
        self.assertIn("vp = (ViewportShape_struct *)shape", c)
        self.assertIn("vp->motion", c)
        self.assertIn("vp->millisperpix", c)
        self.assertIn("VIEWPORT_MOTION_LEFT2RIGHT", c)
        self.assertIn("millisperpix=140", c)
        self.assertIn("motion=LEFT2RIGHT", c)
        self.assertIn("vp->ox = ox_new", c)
        self.assertIn("return true", c)
        self.assertIn("return false", c)
        self.assertIn("ViewportShape_enum_value", c)
        self.assertTrue(c.rstrip().endswith("}"))

    def test_draw_c_stub_casts(self) -> None:
        c = self.vp.draw_c()
        self.assertIn("bool ViewportShape_draw(void *shape)", c)
        self.assertIn("(ViewportShape_struct *)shape", c)
        self.assertIn("return false", c)


if __name__ == "__main__":
    unittest.main()
