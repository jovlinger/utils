"""Shapepack iteration and XYShape root collection from static roots."""

from __future__ import annotations

import unittest
from pathlib import Path
from typing import List

from shapes.bitmap import BitMapShape
from shapes.l2r import L2RShape
from shapes.mem import (
    TA_XY_ROOT_LIST_IDX,
    bind_static_root_list,
    clear_static_root_lists,
    collect_xy_roots,
)
from shapes.shape import Shape
from shapes.shapepack import (
    TA_PACK_TAG_3x10,
    TA_PACK_TAG_6x5,
    shapepack_encode,
    shapepack_unpack,
    shapepack_word_ends,
)
from shapes.xy import XYShape


class ShapepackEndTests(unittest.TestCase):
    def test_partial_word_ends_when_last_index_is_zero(self) -> None:
        words: List[int] = shapepack_encode([5, 6], TA_PACK_TAG_3x10, 8) or []
        # First word holds 5, 6, and padding 0 in its last index.
        self.assertEqual(shapepack_word_ends(words[0]), 1)
        self.assertEqual(shapepack_unpack(words), [5, 6])

    def test_full_word_continues_to_terminator(self) -> None:
        words: List[int] = shapepack_encode([1, 2, 3, 4], TA_PACK_TAG_3x10, 8) or []
        self.assertEqual(shapepack_word_ends(words[0]), 0)
        self.assertEqual(shapepack_word_ends(words[-1]), 1)
        self.assertEqual(shapepack_unpack(words), [1, 2, 3, 4])

    def test_later_words_after_last_index_zero_are_not_read(self) -> None:
        first: List[int] = shapepack_encode([7, 8], TA_PACK_TAG_3x10, 8) or []
        later: List[int] = shapepack_encode([9, 10, 11], TA_PACK_TAG_3x10, 8) or []
        self.assertEqual(shapepack_unpack([first[0]] + later), [7, 8])

    def test_zero_before_last_index_does_not_end(self) -> None:
        # Six 5-bit indexes: 1, 0, 2, 3, 4, 5. Last index is 5.
        word: int = 1 | (0 << 5) | (2 << 10) | (3 << 15) | (4 << 20) | (5 << 25)
        word |= TA_PACK_TAG_6x5 << 30
        self.assertEqual(shapepack_word_ends(word), 0)
        term: int = TA_PACK_TAG_6x5 << 30
        self.assertEqual(shapepack_unpack([word, term]), [1, 2, 3, 4, 5])

    def test_generated_c_walks_end_on_last_index(self) -> None:
        root = Path(__file__).resolve().parents[3]
        text = (root / "shapes" / "generated" / "dispatch.gen.c").read_text(
            encoding="ascii"
        )
        self.assertIn("The list ends when the last index in this word is 0.", text)
        self.assertNotIn("if (!any_nz)", text)


class XYRootTraceTests(unittest.TestCase):
    def setUp(self) -> None:
        Shape.clear_slots()
        clear_static_root_lists()

    def tearDown(self) -> None:
        Shape.clear_slots()
        clear_static_root_lists()

    def test_packed_list_on_static_root_reaches_high_xy(self) -> None:
        child = BitMapShape(w=2, h=2)
        Shape.bind_slot(5, child)
        Shape.bind_slot(920, XYShape(child_idx=5))
        Shape.bind_slot(921, XYShape(child_idx=5))
        self.assertEqual(bind_static_root_list(TA_XY_ROOT_LIST_IDX, [921, 920]), 0)
        self.assertEqual(collect_xy_roots(), [921, 920])

    def test_unreachable_xy_is_not_collected(self) -> None:
        Shape.bind_slot(930, XYShape(child_idx=5))
        Shape.bind_slot(5, BitMapShape(w=1, h=1))
        self.assertEqual(collect_xy_roots(), [])

    def test_xy_stored_at_static_root_is_collected(self) -> None:
        Shape.bind_slot(10, XYShape(child_idx=5))
        self.assertEqual(collect_xy_roots(), [10])

    def test_trace_follows_l2r_children_without_adding_content(self) -> None:
        words = shapepack_encode([4], TA_PACK_TAG_3x10, 8)
        Shape.bind_slot(4, BitMapShape(w=1, h=1))
        Shape.bind_slot(12, L2RShape(pack=words, n_items=1))
        self.assertEqual(collect_xy_roots(), [])

    def test_root_index_must_be_below_64(self) -> None:
        self.assertEqual(bind_static_root_list(64, [920]), -1)


if __name__ == "__main__":
    unittest.main()
