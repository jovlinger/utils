"""Each text field is updated, drawn, and queried for dirty once.

Example: two text fields. One L2RShape lays out the glyphs for "1,2,3".
The other L2RShape lays out the glyphs for "a,b,c".
The test calls the operation on every shape stored in the shape table,
which is the pass over all shapes. Each of the two text fields must be
handled once, so twice in total. The same count holds for update, draw,
and the dirty query.

update_all and draw_all are module-level functions. They take no shape
argument, visit every shape stored in the shape table, and call the
operation once on each of them. is_dirty is a module-level function and
takes one shape.
"""

from __future__ import annotations

import unittest
from typing import Callable, Dict, List, Optional

from shapes import BitMapShape, L2RShape, Shape
from shapes.constants import TA_SHAPE_MAX
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_encode
from shapes.shape import (
    draw_all,
    is_dirty,
    shape_table_clear,
    shape_table_get,
    shape_table_set,
    update_all,
)

DIGITS_L2R_IDX: int = 200
LETTERS_L2R_IDX: int = 201


def glyph_idx(ch: str) -> int:
    """Glyph table index: ASCII 32 is index 1."""
    return 1 + ord(ch) - 32


class DispatchCallCountTests(unittest.TestCase):
    def setUp(self) -> None:
        shape_table_clear()
        self.glyphs: List[BitMapShape] = []
        for ch in "123abc":
            glyph: BitMapShape = BitMapShape(w=6, h=12)
            shape_table_set(glyph_idx(ch), glyph)
            self.glyphs.append(glyph)

        digits_words = shapepack_encode(
            [glyph_idx(ch) for ch in "123"], TA_PACK_TAG_3x10, 8
        )
        letters_words = shapepack_encode(
            [glyph_idx(ch) for ch in "abc"], TA_PACK_TAG_3x10, 8
        )
        self.digits: L2RShape = L2RShape(pack=digits_words, n_items=3)
        self.letters: L2RShape = L2RShape(pack=letters_words, n_items=3)
        shape_table_set(DIGITS_L2R_IDX, self.digits)
        shape_table_set(LETTERS_L2R_IDX, self.letters)
        self.text_fields: List[L2RShape] = [self.digits, self.letters]
        self.calls: Dict[str, List[int]] = {
            "update": [],
            "draw": [],
            "dirty": [],
        }
        obj: Shape
        for obj in self.text_fields + self.glyphs:
            self._count(obj)

    def tearDown(self) -> None:
        shape_table_clear()

    def _count(self, obj: Shape) -> None:
        update: Callable[[int], None] = obj.update
        draw: Callable[[], None] = obj.draw
        dirty: Callable[[], int] = obj.any_dirty

        def counted_update(time_millis: int) -> None:
            self.calls["update"].append(id(obj))
            update(time_millis)

        def counted_draw() -> None:
            self.calls["draw"].append(id(obj))
            draw()

        def counted_dirty() -> int:
            self.calls["dirty"].append(id(obj))
            return dirty()

        obj.update = counted_update  # type: ignore[method-assign]
        obj.draw = counted_draw  # type: ignore[method-assign]
        obj.any_dirty = counted_dirty  # type: ignore[method-assign]

    def _each_shape_in_table(self) -> List[Shape]:
        """Every shape object stored in the 10-bit shape table."""
        found: List[Shape] = []
        idx: int
        for idx in range(int(TA_SHAPE_MAX)):
            shape: Optional[Shape] = shape_table_get(idx)
            if shape is not None:
                found.append(shape)
        return found

    def _assert_once_per_text_field(self, name: str) -> None:
        seen: List[int] = self.calls[name]
        self.assertEqual(seen.count(id(self.digits)), 1)
        self.assertEqual(seen.count(id(self.letters)), 1)
        text_ids = {id(self.digits), id(self.letters)}
        self.assertEqual(len([i for i in seen if i in text_ids]), 2)

    def _assert_once_per_object(self, name: str) -> None:
        seen: List[int] = self.calls[name]
        obj: Shape
        for obj in self.text_fields + self.glyphs:
            self.assertEqual(
                seen.count(id(obj)),
                1,
                f"{name} called {seen.count(id(obj))} times on {type(obj).__name__}",
            )

    def test_update_once_per_text_field(self) -> None:
        update_all(0)
        self._assert_once_per_text_field("update")
        self._assert_once_per_object("update")

    def test_draw_once_per_text_field(self) -> None:
        draw_all()
        self._assert_once_per_text_field("draw")
        self._assert_once_per_object("draw")

    def test_dirty_once_per_text_field(self) -> None:
        shape: Shape
        for shape in self._each_shape_in_table():
            is_dirty(shape)
        self._assert_once_per_text_field("dirty")
        self._assert_once_per_object("dirty")


if __name__ == "__main__":
    unittest.main()
