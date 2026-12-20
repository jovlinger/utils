"""Packing self-tests: registered shape tags pack into generated dispatch.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

import struct
import unittest
from pathlib import Path
from typing import List, Sequence, Tuple, Type

from shapes import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_BITMAP,
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_RECOLOR,
    TA_SHAPE_TAG_SWAP,
    TA_SHAPE_TAG_T2B,
    TA_SHAPE_TAG_VIEWPORT,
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
)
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
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_decode_word, shapepack_encode


# (class, TA_SHAPE_TAG_*, c_update, c_draw) packed into dispatch switches.
_DISPATCH_PACK: Sequence[Tuple[Type[Shape], int, str, str]] = (
    (BitMapShape, TA_SHAPE_TAG_BITMAP, "BitMapShape_update", "BitMapShape_draw"),
    (L2RShape, TA_SHAPE_TAG_L2R, "L2RShape_update", "L2RShape_draw"),
    (ViewportShape, TA_SHAPE_TAG_VIEWPORT, "ViewportShape_update", "ViewportShape_draw"),
    (SwapShape, TA_SHAPE_TAG_SWAP, "SwapShape_update", "SwapShape_draw"),
    (T2BShape, TA_SHAPE_TAG_T2B, "T2BShape_update", "T2BShape_draw"),
    (RecolorShape, TA_SHAPE_TAG_RECOLOR, "RecolorShape_update", "RecolorShape_draw"),
    (XYShape, TA_SHAPE_TAG_XY, "XYShape_update", "XYShape_draw"),
)


class DispatchPackingTests(unittest.TestCase):
    def test_all_library_shapes_registered_in_enum_order(self) -> None:
        content: List[Type[Shape]] = ContentShape.walk_registered()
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
        self.assertEqual([int(c.enum_value) for c in content], [1, 2, 3, 4, 5, 6])
        walked: List[Type[Shape]] = Shape.walk_registered()
        names: List[str] = [c.__name__ for c in walked]
        self.assertEqual(
            names,
            [
                "BitMapShape",
                "L2RShape",
                "ViewportShape",
                "SwapShape",
                "T2BShape",
                "RecolorShape",
                "XYShape",
            ],
        )
        tags: List[int] = [int(c.enum_value) for c in walked]
        self.assertEqual(tags, [1, 2, 3, 4, 5, 6, 7])

    def test_enum_value_packs_as_uint8_tag(self) -> None:
        """tag+dirty prefix is little-endian uint8,uint8; tags fit 8 bits."""
        for cls, tag, _u, _d in _DISPATCH_PACK:
            self.assertEqual(int(cls.enum_value), tag)
            self.assertGreaterEqual(tag, 0)
            self.assertLessEqual(tag, 255)
            blob: bytes = struct.pack("<BB", tag, 0)
            got_tag, got_dirty = struct.unpack("<BB", blob)
            self.assertEqual((got_tag, got_dirty), (tag, 0), cls.__name__)

    def test_idx_table_still_10bit(self) -> None:
        self.assertEqual(TA_SHAPE_MAX, 1024)
        self.assertEqual(TA_SD_SLOTS, 1024)
        self.assertEqual(TA_SHAPE_MAX, TA_SD_SLOTS)

    def test_generated_switches_pack_every_tag_case(self) -> None:
        text: str = render_dispatch()
        update_c: str = Shape.emit_update_dispatch_c()
        draw_c: str = Shape.emit_draw_dispatch_c()
        for cls, tag, update_name, draw_name in _DISPATCH_PACK:
            case: str = f"/* {tag} */\n    case {cls.__name__}_enum_value:"
            self.assertIn(case, update_c, cls.__name__)
            self.assertIn(case, draw_c, cls.__name__)
            self.assertIn(f"{update_name}(self, time_millis);", update_c)
            self.assertIn(f"{draw_name}(self);", draw_c)
            self.assertNotIn(f"{draw_name}(self, time_millis)", draw_c)
            self.assertIn(f"#define {cls.__name__}_enum_value {tag}", text)

    def test_generated_file_matches_emitters_and_packs_all_seven(self) -> None:
        gen_path: Path = (
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "dispatch.gen.c"
        )
        text: str = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_dispatch())
        for _cls, tag, update_name, draw_name in _DISPATCH_PACK:
            self.assertIn(f"/* {tag} */", text)
            self.assertIn(update_name, text)
            self.assertIn(draw_name, text)

    def test_python_dispatch_update_draw_each_registered_shape(self) -> None:
        fixtures: List[Shape] = [
            bitmap_body_fixture(),
            l2r_body_fixture(),
            body_fixture(),
            swap_body_fixture(),
            t2b_body_fixture(),
            recolor_body_fixture(),
            xy_body_fixture(),
        ]
        self.assertEqual(len(fixtures), 7)
        for shape in fixtures:
            shape.dirty = 1
            self.assertIsNone(Shape.dispatch_update(shape, 0))
            self.assertEqual(shape.dirty, 0, type(shape).__name__)
            shape.dirty = 1
            self.assertIsNone(Shape.dispatch_draw(shape))
            self.assertEqual(shape.dirty, 0, type(shape).__name__)

    def test_l2r_shapepack_still_packs_10bit_idxs(self) -> None:
        """Dispatch registration must not disturb shapepack 10-bit idx packing."""
        words = shapepack_encode([1, 2, 3], TA_PACK_TAG_3x10, 8)
        self.assertIsNotNone(words)
        assert words is not None
        self.assertEqual(shapepack_decode_word(words[0], 8), [1, 2, 3])
        self.assertEqual(shapepack_decode_word(words[1], 8), [])

    def test_makefile_runs_packing_tests(self) -> None:
        mk: str = (
            Path(__file__).resolve().parents[3] / "Makefile"
        ).read_text(encoding="ascii")
        self.assertIn("test_dispatch_packing.py", mk)
        self.assertIn("dispatch.gen.c", mk)


if __name__ == "__main__":
    unittest.main()
