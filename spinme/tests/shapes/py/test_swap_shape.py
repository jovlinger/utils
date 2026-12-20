"""Pure-Python tests for SwapShape update/draw, bind, and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

import inspect
import struct
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from shapes import (
    TA_SHAPE_TAG_SWAP,
    TA_SWAP_MAX,
    Shape,
    SwapShape,
)
from shapes.emitters_c import swap_draw_c, swap_update_c
from shapes.gen_c_methods import render_swap_methods, swap_body_fixture
from shapes.pack66 import pack66_rgba


@dataclass
class _Child:
    w: int
    h: int
    pixels: Optional[List[int]] = field(default=None)


def _c_test_children() -> Dict[int, _Child]:
    """1:1 tests/shapes/c/test_shape_swap.c bitmaps a/b at idxs 1/2."""
    px_a: List[int] = [pack66_rgba(1, 0, 0, 3), 0, 0, 0]
    px_b: List[int] = [pack66_rgba(0, 1, 0, 3), 0, 0, 0]
    return {
        1: _Child(w=2, h=2, pixels=px_a),
        2: _Child(w=2, h=2, pixels=px_b),
    }


class SwapShapeExemplarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sw = swap_body_fixture()

    def test_enum_value_is_c_tag(self) -> None:
        self.assertEqual(SwapShape.enum_value, TA_SHAPE_TAG_SWAP)
        self.assertEqual(SwapShape.enum_value, 4)
        self.assertEqual(self.sw.tag, SwapShape.enum_value)

    def test_is_shape_subclass(self) -> None:
        self.assertTrue(issubclass(SwapShape, Shape))
        self.assertIsInstance(self.sw, Shape)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(SwapShape.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(SwapShape.draw).parameters),
            ["self"],
        )

    def test_update_clears_dirty_static(self) -> None:
        self.sw.dirty = 1
        self.assertIsNone(self.sw.update(999))
        self.assertEqual(self.sw.dirty, 0)
        self.assertEqual(self.sw.w, 2)
        self.assertEqual(self.sw.h, 2)
        self.assertEqual(self.sw.n, 2)
        self.assertEqual(self.sw.active, 0)
        self.assertEqual(self.sw.child_idx[0], 1)
        self.assertEqual(self.sw.child_idx[1], 2)

    def test_draw_clears_dirty(self) -> None:
        self.sw.dirty = 1
        self.assertIsNone(self.sw.draw())
        self.assertEqual(self.sw.dirty, 0)

    def test_struct_c_isomorphism(self) -> None:
        decl = self.sw.struct_c()
        self.assertIn("typedef struct SwapShape_struct", decl)
        self.assertIn("} SwapShape_struct;", decl)
        for field_name in (
            "uint8_t tag",
            "uint8_t dirty",
            "uint16_t w",
            "uint16_t h",
            "ta_pack66_t *pixels",
            "unsigned n",
            "unsigned active",
            f"unsigned child_idx[{TA_SWAP_MAX}]",
        ):
            self.assertIn(field_name, decl)
        self.assertIn("ta_shape_swap_t", decl)
        self.assertIn("Class.enum_value", decl)

    def test_prefix_struct_pack(self) -> None:
        """tag+dirty+w+h prefix matches little-endian C layout before pointers."""
        blob = struct.pack("<BBHH", 4, 0, 2, 2)
        self.assertEqual(len(blob), 6)
        tag, dirty, w, h = struct.unpack("<BBHH", blob)
        self.assertEqual((tag, dirty, w, h), (4, 0, 2, 2))

    def test_n_active_child_idx_pack(self) -> None:
        """n, active, child_idx[8] pack as unsigned after the pixels pointer."""
        idxs = list(self.sw.child_idx)
        self.assertEqual(len(idxs), TA_SWAP_MAX)
        blob = struct.pack("<II" + "I" * TA_SWAP_MAX, self.sw.n, self.sw.active, *idxs)
        n, active = struct.unpack_from("<II", blob)
        kids = struct.unpack_from("<" + "I" * TA_SWAP_MAX, blob, 8)
        self.assertEqual((n, active), (2, 0))
        self.assertEqual(kids[0], 1)
        self.assertEqual(kids[1], 2)
        self.assertEqual(kids[2:], (0,) * (TA_SWAP_MAX - 2))

    def test_emitters_loaded_from_separate_file(self) -> None:
        self.assertEqual(SwapShape.update_c.__module__, "shapes.emitters_c")
        self.assertEqual(SwapShape.draw_c.__module__, "shapes.emitters_c")
        self.assertIs(SwapShape.update_c, swap_update_c)
        self.assertIs(SwapShape.draw_c, swap_draw_c)
        self.assertIsNot(SwapShape.update_c, Shape.update_c)

    def test_update_c_emits_void_dirty_field(self) -> None:
        c = self.sw.update_c()
        self.assertIn(
            "void SwapShape_update(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool SwapShape_update", c)
        self.assertIn("sw->dirty = 0", c)
        self.assertIn("w=2", c)
        self.assertIn("h=2", c)
        self.assertIn("n=2", c)
        self.assertIn("active=0", c)
        self.assertIn("SwapShape_enum_value", c)
        self.assertIn("Python SwapShape.update", c)

    def test_draw_c_void_clears_dirty(self) -> None:
        c = self.sw.draw_c()
        self.assertIn("void SwapShape_draw(void *self)", c)
        self.assertNotIn(
            "void SwapShape_draw(void *self, uint32_t time_millis)", c
        )
        self.assertIn("(SwapShape_struct *)self", c)
        self.assertIn("sw->dirty = 0", c)
        self.assertIn("Bbox skip stub", c)
        self.assertIn("ta_shape_swap_bind", c)

    def test_generated_c_matches_emitters(self) -> None:
        gen_path = (
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "swap_methods.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_swap_methods())
        self.assertIn(self.sw.update_c().rstrip(), text)
        self.assertIn(self.sw.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("swap_methods.gen.c", mk)
        self.assertIn("shapes/swap.py", mk)


class SwapBindMirrorTests(unittest.TestCase):
    """1:1 with tests/shapes/c/test_shape_swap.c CHECKs (Python only)."""

    def test_bind_aliases_active_child_pixels(self) -> None:
        sw = swap_body_fixture()
        table = _c_test_children()
        self.assertEqual(sw.bind(table), 0)
        self.assertEqual((sw.w, sw.h), (2, 2))
        self.assertIs(sw.pixels, table[1].pixels)
        self.assertEqual(sw.active_idx(), 1)

    def test_set_active_rebinds_and_marks_dirty(self) -> None:
        sw = swap_body_fixture()
        table = _c_test_children()
        self.assertEqual(sw.bind(table), 0)
        sw.dirty = 0
        self.assertEqual(sw.set_active(1, table), 0)
        self.assertEqual(sw.dirty, 1)
        self.assertIs(sw.pixels, table[2].pixels)
        self.assertEqual(sw.active_idx(), 2)

    def test_set_active_out_of_range_fails(self) -> None:
        sw = swap_body_fixture()
        table = _c_test_children()
        self.assertEqual(sw.bind(table), 0)
        self.assertEqual(sw.set_active(2, table), -1)

    def test_bind_mismatched_child_size_fails(self) -> None:
        sw = swap_body_fixture()
        table = _c_test_children()
        table[2].w = 3
        self.assertEqual(sw.bind(table), -1)
        table[2].w = 2
        self.assertEqual(sw.set_active(0, table), 0)
        self.assertIs(sw.pixels, table[1].pixels)

    def test_bind_missing_child_fails(self) -> None:
        sw = swap_body_fixture()
        self.assertEqual(sw.bind({}), -1)

    def test_bind_n_zero_fails(self) -> None:
        sw = swap_body_fixture()
        sw.n = 0
        self.assertEqual(sw.bind(_c_test_children()), -1)

    def test_bind_n_over_max_fails(self) -> None:
        sw = swap_body_fixture()
        sw.n = TA_SWAP_MAX + 1
        self.assertEqual(sw.bind(_c_test_children()), -1)

    def test_active_idx_unbound_is_zero(self) -> None:
        sw = SwapShape()
        self.assertEqual(sw.active_idx(), 0)


if __name__ == "__main__":
    unittest.main()
