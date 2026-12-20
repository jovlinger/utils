"""Python shape tests combined by subject."""

from __future__ import annotations
from shapes.shape import draw_all, is_dirty, shape_table_clear, shape_table_set, update_all

# ---- from test_bitmap_shape.py ----
"""Pure-Python tests for BitMapShape update/draw and C emitters."""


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
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "dispatch.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertIn(render_bitmap_methods().rstrip(), text)
        self.assertIn(self.bm.update_c().rstrip(), text)
        self.assertIn(self.bm.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("dispatch.gen.c", mk)
        self.assertIn("shapes/bitmap.py", mk)

# ---- from test_l2r_shape.py ----
"""Pure-Python tests for L2RShape update/draw, shapepack, and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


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
class _l2r_shape_Child:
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
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "dispatch.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertIn(render_l2r_methods().rstrip(), text)
        self.assertIn(self.l2r.update_c().rstrip(), text)
        self.assertIn(self.l2r.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("dispatch.gen.c", mk)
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
        table: Dict[int, _l2r_shape_Child] = {
            1: _l2r_shape_Child(w=10, h=8),
            2: _l2r_shape_Child(w=5, h=12),
            3: _l2r_shape_Child(w=3, h=4),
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

# ---- from test_t2b_shape.py ----
"""Pure-Python tests for T2BShape update/draw, size/ox, and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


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
class _t2b_shape_Child:
    tag: int
    w: int
    h: int


def _t2b_shape_c_test_children() -> Dict[int, _t2b_shape_Child]:
    """1:1 tests/shapes/c/test_shape_t2b.c bitmaps a/b/c at idxs 1/2/3."""
    return {
        1: _t2b_shape_Child(tag=TA_SHAPE_TAG_BITMAP, w=10, h=8),
        2: _t2b_shape_Child(tag=TA_SHAPE_TAG_BITMAP, w=5, h=12),
        3: _t2b_shape_Child(tag=TA_SHAPE_TAG_BITMAP, w=3, h=4),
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
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "dispatch.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertIn(render_t2b_methods().rstrip(), text)
        self.assertIn(self.t2b.update_c().rstrip(), text)
        self.assertIn(self.t2b.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("dispatch.gen.c", mk)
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
        self.assertEqual(t2b.compute_size(_t2b_shape_c_test_children()), 0)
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
        table = _t2b_shape_c_test_children()
        table[2] = _t2b_shape_Child(tag=99, w=5, h=12)
        self.assertEqual(t2b.compute_size(table), -1)

    def test_compute_size_accepts_l2r_child(self) -> None:
        t2b = t2b_body_fixture()
        table = _t2b_shape_c_test_children()
        table[2] = _t2b_shape_Child(tag=TA_SHAPE_TAG_L2R, w=5, h=12)
        self.assertEqual(t2b.compute_size(table), 0)
        self.assertEqual((t2b.w, t2b.h), (10, 27))

# ---- from test_viewport_shape.py ----
"""Pure-Python tests for ViewportShape update/draw and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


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
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "dispatch.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertIn(render_methods().rstrip(), text)
        self.assertIn(self.vp.update_c().rstrip(), text)
        self.assertIn(self.vp.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("dispatch.gen.c", mk)
        self.assertIn("shapes-c-methods", mk)

# ---- from test_swap_shape.py ----
"""Pure-Python tests for SwapShape update/draw, bind, and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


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
class _swap_shape_Child:
    w: int
    h: int
    pixels: Optional[List[int]] = field(default=None)


def _swap_shape_c_test_children() -> Dict[int, _swap_shape_Child]:
    """1:1 tests/shapes/c/test_shape_swap.c bitmaps a/b at idxs 1/2."""
    px_a: List[int] = [pack66_rgba(1, 0, 0, 3), 0, 0, 0]
    px_b: List[int] = [pack66_rgba(0, 1, 0, 3), 0, 0, 0]
    return {
        1: _swap_shape_Child(w=2, h=2, pixels=px_a),
        2: _swap_shape_Child(w=2, h=2, pixels=px_b),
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
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "dispatch.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertIn(render_swap_methods().rstrip(), text)
        self.assertIn(self.sw.update_c().rstrip(), text)
        self.assertIn(self.sw.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("dispatch.gen.c", mk)
        self.assertIn("shapes/swap.py", mk)


class SwapBindMirrorTests(unittest.TestCase):
    """1:1 with tests/shapes/c/test_shape_swap.c CHECKs (Python only)."""

    def test_bind_aliases_active_child_pixels(self) -> None:
        sw = swap_body_fixture()
        table = _swap_shape_c_test_children()
        self.assertEqual(sw.bind(table), 0)
        self.assertEqual((sw.w, sw.h), (2, 2))
        self.assertIs(sw.pixels, table[1].pixels)
        self.assertEqual(sw.active_idx(), 1)

    def test_set_active_rebinds_and_marks_dirty(self) -> None:
        sw = swap_body_fixture()
        table = _swap_shape_c_test_children()
        self.assertEqual(sw.bind(table), 0)
        sw.dirty = 0
        self.assertEqual(sw.set_active(1, table), 0)
        self.assertEqual(sw.dirty, 1)
        self.assertIs(sw.pixels, table[2].pixels)
        self.assertEqual(sw.active_idx(), 2)

    def test_set_active_out_of_range_fails(self) -> None:
        sw = swap_body_fixture()
        table = _swap_shape_c_test_children()
        self.assertEqual(sw.bind(table), 0)
        self.assertEqual(sw.set_active(2, table), -1)

    def test_bind_mismatched_child_size_fails(self) -> None:
        sw = swap_body_fixture()
        table = _swap_shape_c_test_children()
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
        self.assertEqual(sw.bind(_swap_shape_c_test_children()), -1)

    def test_bind_n_over_max_fails(self) -> None:
        sw = swap_body_fixture()
        sw.n = TA_SWAP_MAX + 1
        self.assertEqual(sw.bind(_swap_shape_c_test_children()), -1)

    def test_active_idx_unbound_is_zero(self) -> None:
        sw = SwapShape()
        self.assertEqual(sw.active_idx(), 0)

# ---- from test_recolor_shape.py ----
"""Pure-Python tests for RecolorShape update/draw, bake, and C emitters.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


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
class _recolor_shape_Child:
    w: int
    h: int
    pixels: Optional[List[int]]


def _recolor_shape_c_test_child() -> _recolor_shape_Child:
    """1:1 tests/shapes/c/test_shape_recolor.c child_px[4]."""
    return _recolor_shape_Child(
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
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "dispatch.gen.c"
        )
        text = gen_path.read_text(encoding="ascii")
        self.assertIn(render_recolor_methods().rstrip(), text)
        self.assertIn(self.rc.update_c().rstrip(), text)
        self.assertIn(self.rc.draw_c().rstrip(), text)

    def test_makefile_regen_depends_on_emitters(self) -> None:
        mk = (Path(__file__).resolve().parents[3] / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("dispatch.gen.c", mk)
        self.assertIn("shapes/recolor.py", mk)


class RecolorBakeMirrorTests(unittest.TestCase):
    """1:1 with tests/shapes/c/test_shape_recolor.c CHECKs (Python only)."""

    def test_bake_white_to_red_preserves_a2(self) -> None:
        rc = recolor_body_fixture()
        table: Dict[int, _recolor_shape_Child] = {1: _recolor_shape_c_test_child()}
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
        self.assertEqual(rc.bake({1: _recolor_shape_c_test_child()}), 0)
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
        self.assertEqual(rc.bake({1: _recolor_shape_c_test_child()}), 0)
        assert rc.pixels is not None
        self.assertEqual(unpack66(rc.pixels[0]), (10, 20, 30, 1))

    def test_bake_missing_child_fails(self) -> None:
        rc = recolor_body_fixture()
        self.assertEqual(rc.bake({}), -1)

    def test_bake_null_pixels_fails(self) -> None:
        rc = recolor_body_fixture()
        rc.pixels = None
        self.assertEqual(rc.bake({1: _recolor_shape_c_test_child()}), -1)

    def test_bake_child_no_pixels_fails(self) -> None:
        rc = recolor_body_fixture()
        self.assertEqual(rc.bake({1: _recolor_shape_Child(w=2, h=2, pixels=None)}), -1)

# ---- from test_xy_shape.py ----
"""Pure-Python tests for ContentShape vs XYShape type hierarchy.

Happy path: L2R rejects XY; XY accepts ContentShape child; ContentShape
register vs XY register. Also Viewport/T2B/Recolor/Swap reject XY, and
generated C tag-reject helper.

Does not touch spinme/host/tests (frozen C/golden regression gate).
Does not swap DRAW_CORE onto IR.
"""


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


def _xy_shape_bitmap(idx_note: int = 0) -> BitMapShape:
    _ = idx_note
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=2, h=2, pixels=[ink, ink, ink, ink])


class ContentVsXYHierarchyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bm: BitMapShape = _xy_shape_bitmap()
        self.xy: XYShape = xy_body_fixture()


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
        other = _xy_shape_bitmap()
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
        shape_table_clear()
        shape_table_set(1, self.xy)
        self.xy.dirty = 1
        ContentShape.dispatch_update(0)
        self.assertEqual(self.xy.dirty, 1)
        ContentShape.dispatch_draw()
        self.assertEqual(self.xy.dirty, 1)
        XYShape.dispatch_update(0)
        self.assertEqual(self.xy.dirty, 0)
        self.xy.dirty = 1
        XYShape.dispatch_draw()
        self.assertEqual(self.xy.dirty, 0)
        shape_table_clear()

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
        gen_path: Path = _SHAPES_DIR / "generated" / "dispatch.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertIn(render_xy_methods().rstrip(), text)
        self.assertIn(self.xy.update_c().rstrip(), text)
        self.assertIn(self.xy.draw_c().rstrip(), text)
        self.assertIn(self.xy.dirty_c().rstrip(), text)
        self.assertIn("share_child_pixmap", text)
        self.assertIn("not TA_SD_TAG_XY=3", text)

    def test_generated_dispatch_file_matches_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "dispatch.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertIn(render_dispatch().rstrip(), text)

    def test_xy_methods_and_dispatch_compile(self) -> None:
        files = [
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
        self.assertIn("test_shapes_classes.py", mk)
        self.assertIn("dispatch.gen.c", mk)
        self.assertIn("shapes/xy.py", mk)
        host_mk: str = (_SPINME_DIR / "host" / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("dispatch.gen.c", host_mk)
        self.assertIn("DRAW_CORE := $(DRAW_CORE) $(IR_LINK)", host_mk)

    def test_l2r_tag_unchanged(self) -> None:
        self.assertEqual(L2RShape.enum_value, TA_SHAPE_TAG_L2R)
        self.assertEqual(TA_SHAPE_TAG_L2R, 2)


if __name__ == "__main__":
    unittest.main()
