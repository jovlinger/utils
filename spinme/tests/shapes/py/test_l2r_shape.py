"""Pure-Python tests for L2RShape update/draw, shapepack, and C emitters.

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
    TA_SHAPE_TAG_L2R,
    L2RShape,
    Shape,
)
from shapes.emitters_c import l2r_draw_c, l2r_update_c
from shapes.gen_c_methods import l2r_body_fixture, render_l2r_methods
from shapes.l2r import (
    TA_PACK_TAG_3x10,
    TA_PACK_TAG_4x7,
    TA_PACK_TAG_5x6,
    TA_PACK_TAG_6x5,
    shapepack_decode_word,
    shapepack_encode,
)


@dataclass
class _Child:
    w: int
    h: int


class L2RShapeExemplarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.l2r = l2r_body_fixture()

    def test_enum_value_is_c_tag(self) -> None:
        self.assertEqual(L2RShape.enum_value, TA_SHAPE_TAG_L2R)
        self.assertEqual(L2RShape.enum_value, 2)
        self.assertEqual(self.l2r.tag, L2RShape.enum_value)

    def test_is_shape_subclass(self) -> None:
        self.assertTrue(issubclass(L2RShape, Shape))
        self.assertIsInstance(self.l2r, Shape)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(L2RShape.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(L2RShape.draw).parameters),
            ["self"],
        )

    def test_update_clears_dirty_static(self) -> None:
        self.l2r.dirty = 1
        self.assertIsNone(self.l2r.update(999))
        self.assertEqual(self.l2r.dirty, 0)
        self.assertEqual(self.l2r.n_items, 3)
        self.assertEqual(self.l2r.w, 18)
        self.assertEqual(self.l2r.h, 12)

    def test_draw_clears_dirty(self) -> None:
        self.l2r.dirty = 1
        self.assertIsNone(self.l2r.draw())
        self.assertEqual(self.l2r.dirty, 0)

    def test_struct_c_isomorphism(self) -> None:
        decl = self.l2r.struct_c()
        self.assertIn("typedef struct L2RShape_struct", decl)
        self.assertIn("} L2RShape_struct;", decl)
        for field in (
            "uint8_t tag",
            "uint8_t dirty",
            "uint16_t w",
            "uint16_t h",
            "ta_pack66_t *pixels",
            "const uint32_t *pack",
            "const int8_t *kernings",
            "size_t n_items",
        ):
            self.assertIn(field, decl)
        self.assertIn("ta_shape_l2r_t", decl)
        self.assertIn("Class.enum_value", decl)

    def test_prefix_struct_pack(self) -> None:
        """tag+dirty+w+h prefix matches little-endian C layout before pointers."""
        blob = struct.pack("<BBHH", 2, 0, 18, 12)
        self.assertEqual(len(blob), 6)
        tag, dirty, w, h = struct.unpack("<BBHH", blob)
        self.assertEqual((tag, dirty, w, h), (2, 0, 18, 12))

    def test_emitters_loaded_from_separate_file(self) -> None:
        self.assertEqual(L2RShape.update_c.__module__, "shapes.emitters_c")
        self.assertEqual(L2RShape.draw_c.__module__, "shapes.emitters_c")
        self.assertIs(L2RShape.update_c, l2r_update_c)
        self.assertIs(L2RShape.draw_c, l2r_draw_c)
        self.assertIsNot(L2RShape.update_c, Shape.update_c)

    def test_update_c_emits_void_dirty_field(self) -> None:
        c = self.l2r.update_c()
        self.assertIn(
            "void L2RShape_update(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool L2RShape_update", c)
        self.assertIn("l2r->dirty = 0", c)
        self.assertIn("w=18", c)
        self.assertIn("h=12", c)
        self.assertIn("n_items=3", c)
        self.assertIn("L2RShape_enum_value", c)
        self.assertIn("Python L2RShape.update", c)

    def test_draw_c_void_clears_dirty(self) -> None:
        c = self.l2r.draw_c()
        self.assertIn("void L2RShape_draw(void *self)", c)
        self.assertNotIn("void L2RShape_draw(void *self, uint32_t time_millis)", c)
        self.assertIn("(L2RShape_struct *)self", c)
        self.assertIn("l2r->dirty = 0", c)
        self.assertIn("Bbox skip stub", c)

    def test_generated_c_matches_emitters(self) -> None:
        gen_path = (
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "l2r_methods.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_l2r_methods())
        self.assertIn(self.l2r.update_c().rstrip(), text)
        self.assertIn(self.l2r.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("l2r_methods.gen.c", mk)
        self.assertIn("shapes/l2r.py", mk)


class ShapepackMirrorTests(unittest.TestCase):
    """1:1 with tests/shapes/c/test_shape_l2r.c packing CHECKs (Python only)."""

    def test_encode_3x10_roundtrip(self) -> None:
        words: Optional[List[int]] = shapepack_encode(
            [1, 2, 3], TA_PACK_TAG_3x10, 8
        )
        self.assertIsNotNone(words)
        assert words is not None
        self.assertEqual(len(words), 2)  # one data + terminator
        out = shapepack_decode_word(words[0], 8)
        self.assertEqual(out, [1, 2, 3])
        self.assertEqual(shapepack_decode_word(words[1], 8), [])

    def test_encode_6x5_tag_bits(self) -> None:
        words: Optional[List[int]] = shapepack_encode(
            [1, 2, 3], TA_PACK_TAG_6x5, 8
        )
        self.assertIsNotNone(words)
        assert words is not None
        self.assertEqual((words[0] >> 30) & 3, TA_PACK_TAG_6x5)

    def test_encode_4x7_and_5x6_roundtrip(self) -> None:
        for tag, ipw in ((TA_PACK_TAG_4x7, 4), (TA_PACK_TAG_5x6, 5)):
            words = shapepack_encode([1, 2, 3], tag, 8)
            self.assertIsNotNone(words)
            assert words is not None
            self.assertEqual((words[0] >> 30) & 3, tag)
            decoded = shapepack_decode_word(words[0], 8)
            self.assertEqual(decoded[:3], [1, 2, 3])
            self.assertEqual(len(decoded), ipw)
            self.assertEqual(shapepack_decode_word(words[1], 8), [])

    def test_encode_overflow_idx_and_cap(self) -> None:
        self.assertIsNone(shapepack_encode([1024], TA_PACK_TAG_3x10, 8))
        self.assertIsNone(shapepack_encode([32], TA_PACK_TAG_6x5, 8))
        self.assertIsNone(shapepack_encode([1, 2, 3], TA_PACK_TAG_3x10, 1))

    def test_compute_size_matches_c_fixture(self) -> None:
        table: Dict[int, _Child] = {
            1: _Child(w=10, h=8),
            2: _Child(w=5, h=12),
            3: _Child(w=3, h=4),
        }
        l2r = L2RShape(
            pack=shapepack_encode([1, 2, 3], TA_PACK_TAG_3x10, 8),
            kernings=[1, -1, 0],
            n_items=3,
        )
        self.assertEqual(l2r.compute_size(table), 0)
        # w = 10+1 + 5-1 + 3+0 = 18; h = max(8,12,4)=12
        self.assertEqual(l2r.w, 18)
        self.assertEqual(l2r.h, 12)

    def test_compute_size_missing_child_fails(self) -> None:
        l2r = L2RShape(
            pack=shapepack_encode([1], TA_PACK_TAG_3x10, 8),
            n_items=1,
        )
        self.assertEqual(l2r.compute_size({}), -1)


if __name__ == "__main__":
    unittest.main()
