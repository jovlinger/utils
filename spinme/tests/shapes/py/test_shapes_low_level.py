"""Python shape tests combined by subject."""

from __future__ import annotations

# ---- from test_pack66.py ----
"""Pure-Python pack66 packing mirrors host/shape/ta_uilayout.c."""


import struct
import unittest

from shapes.pack66 import (
    TA_PACK66_TRANSPARENT,
    pack66_a2_from_u8,
    pack66_a2_from_weight,
    pack66_a2_weight,
    pack66_rgba,
    unpack66,
)


class Pack66MirrorTests(unittest.TestCase):
    def test_transparent_hole(self) -> None:
        self.assertEqual(pack66_rgba(0, 0, 0, 0), TA_PACK66_TRANSPARENT)
        self.assertNotEqual(pack66_rgba(0, 0, 0, 1), TA_PACK66_TRANSPARENT)

    def test_opaque_rgb(self) -> None:
        px = pack66_rgba(10, 20, 30, 3)
        self.assertEqual(unpack66(px), (10, 20, 30, 3))

    def test_a2_weight_table(self) -> None:
        self.assertEqual(pack66_a2_weight(0), 0)
        self.assertEqual(pack66_a2_weight(1), 1)
        self.assertEqual(pack66_a2_weight(2), 2)
        self.assertEqual(pack66_a2_weight(3), 4)
        self.assertEqual(pack66_a2_from_weight(4), 3)

    def test_a2_from_u8_thresholds(self) -> None:
        self.assertEqual(pack66_a2_from_u8(0), 0)
        self.assertEqual(pack66_a2_from_u8(31), 0)
        self.assertEqual(pack66_a2_from_u8(32), 1)
        self.assertEqual(pack66_a2_from_u8(95), 1)
        self.assertEqual(pack66_a2_from_u8(96), 2)
        self.assertEqual(pack66_a2_from_u8(191), 2)
        self.assertEqual(pack66_a2_from_u8(192), 3)
        self.assertEqual(pack66_a2_from_u8(255), 3)

    def test_bitmap_prefix_struct_pack(self) -> None:
        """tag+dirty+w+h prefix matches little-endian C layout before pixels ptr."""
        blob = struct.pack("<BBHH", 1, 0, 2, 2)
        self.assertEqual(len(blob), 6)
        tag, dirty, w, h = struct.unpack("<BBHH", blob)
        self.assertEqual((tag, dirty, w, h), (1, 0, 2, 2))

# ---- from test_shapepack_mem.py ----
"""Shapepack iteration and XYShape root collection from static roots."""


import unittest
from pathlib import Path
from typing import List

from shapes.bitmap import BitMapShape
from shapes.l2r import L2RShape
from shapes.mem import (
    TA_XY_ROOT_LIST_IDX,
    static_root_list_set,
    clear_static_root_lists,
    fold_xy_roots,
)
from shapes.shape import Shape, shapes
from shapes.shapepack import (
    TA_PACK_TAG_3x10,
    TA_PACK_TAG_6x5,
    shapepack_encode,
    shapepack_get,
    shapepack_word_ends,
)


def packed_indexes(words: List[int]) -> List[int]:
    """Read a packed list position by position with shapepack_get."""
    found: List[int] = []
    i: int = 0
    while True:
        idx: int = shapepack_get(words, i)
        if idx == 0:
            return found
        found.append(idx)
        i += 1


def xy_root_indexes() -> List[int]:
    """Indexes of XYShape roots visited by fold_xy_roots."""
    def take(acc: List[int], shape: object) -> List[int]:
        for idx, stored in enumerate(shapes):
            if stored is shape:
                acc.append(idx)
                break
        return acc

    return fold_xy_roots(take, [])


from shapes.xy import XYShape
from shapes.shape import shape_table_clear, shape_table_set


class ShapepackEndTests(unittest.TestCase):
    def test_partial_word_ends_when_last_index_is_zero(self) -> None:
        words: List[int] = shapepack_encode([5, 6], TA_PACK_TAG_3x10, 8) or []
        # First word holds 5, 6, and padding 0 in its last index.
        self.assertEqual(shapepack_word_ends(words[0]), 1)
        self.assertEqual(packed_indexes(words), [5, 6])

    def test_full_word_continues_to_terminator(self) -> None:
        words: List[int] = shapepack_encode([1, 2, 3, 4], TA_PACK_TAG_3x10, 8) or []
        self.assertEqual(shapepack_word_ends(words[0]), 0)
        self.assertEqual(shapepack_word_ends(words[-1]), 1)
        self.assertEqual(packed_indexes(words), [1, 2, 3, 4])

    def test_later_words_after_last_index_zero_are_not_read(self) -> None:
        first: List[int] = shapepack_encode([7, 8], TA_PACK_TAG_3x10, 8) or []
        later: List[int] = shapepack_encode([9, 10, 11], TA_PACK_TAG_3x10, 8) or []
        self.assertEqual(packed_indexes([first[0]] + later), [7, 8])

    def test_zero_before_last_index_does_not_end(self) -> None:
        # Six 5-bit indexes: 1, 0, 2, 3, 4, 5. Last index is 5.
        word: int = 1 | (0 << 5) | (2 << 10) | (3 << 15) | (4 << 20) | (5 << 25)
        word |= TA_PACK_TAG_6x5 << 30
        self.assertEqual(shapepack_word_ends(word), 0)
        term: int = TA_PACK_TAG_6x5 << 30
        self.assertEqual(packed_indexes([word, term]), [1, 2, 3, 4, 5])

    def test_generated_c_walks_end_on_last_index(self) -> None:
        root = Path(__file__).resolve().parents[3]
        text = (root / "shapes" / "lib" / "ta_shape_dispatch.c").read_text(
            encoding="ascii"
        )
        self.assertIn("The list ends when the last index in this word is 0.", text)
        generated = (root / "shapes" / "generated" / "dispatch.gen.c").read_text(
            encoding="ascii"
        )
        self.assertIn("shapepack_foldl", generated)
        self.assertNotIn("if (!any_nz)", text)


class XYRootTraceTests(unittest.TestCase):
    def setUp(self) -> None:
        shape_table_clear()
        clear_static_root_lists()

    def tearDown(self) -> None:
        shape_table_clear()
        clear_static_root_lists()

    def test_packed_list_on_static_root_reaches_high_xy(self) -> None:
        child = BitMapShape(w=2, h=2)
        shape_table_set(5, child)
        shape_table_set(920, XYShape(child_idx=5))
        shape_table_set(921, XYShape(child_idx=5))
        self.assertEqual(static_root_list_set(TA_XY_ROOT_LIST_IDX, [921, 920]), 0)
        self.assertEqual(xy_root_indexes(), [921, 920])

    def test_unreachable_xy_is_not_collected(self) -> None:
        shape_table_set(930, XYShape(child_idx=5))
        shape_table_set(5, BitMapShape(w=1, h=1))
        self.assertEqual(xy_root_indexes(), [])

    def test_xy_stored_at_static_root_is_collected(self) -> None:
        shape_table_set(10, XYShape(child_idx=5))
        self.assertEqual(xy_root_indexes(), [10])

    def test_trace_follows_l2r_children_without_adding_content(self) -> None:
        words = shapepack_encode([4], TA_PACK_TAG_3x10, 8)
        shape_table_set(4, BitMapShape(w=1, h=1))
        shape_table_set(12, L2RShape(pack=words, n_items=1))
        self.assertEqual(xy_root_indexes(), [])

    def test_root_index_must_be_below_64(self) -> None:
        self.assertEqual(static_root_list_set(64, [920]), -1)

# ---- from test_glyph_bin.py ----
"""Pure-Python tests for GlyphBin GLY1 loader -> BitMapShape objects.

Does not touch spinme/host/tests (frozen C/golden regression gate).
Does not rewrite glyphs.bin: fixtures are valid GLY1 (glyph_file.h).
"""


import struct
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

from shapes.bitmap import BitMapShape
from shapes.glyph_bin import (
    GLY1_MAGIC,
    GLY1_VERSION,
    TA_GLYPH_N,
    GlyphBin,
    GlyphMap,
)
from shapes.pack66 import TA_PACK66_TRANSPARENT, pack66_a2_from_u8, pack66_rgba, unpack66
from shapes.shape import Shape

_glyph_bin_FW_GLYPHS: Path = (
    Path(__file__).resolve().parents[3]
    / "firmware"
    / "waveshare-knob-touch-lcd-1.8"
    / "glyphs.bin"
)


def _glyph_bin_gly1_bytes(
    glyphs: Dict[int, Tuple[int, int, bytes]],
    *,
    height: int = 2,
    letter_shim: int = 1,
    word_shim: int = 3,
) -> bytes:
    """Build a valid GLY1 blob (same layout as glyph_file.h)."""
    keys: List[int] = sorted(glyphs.keys())
    count: int = len(keys)
    index_off: int = 40
    rec_off: int = index_off + count * 8
    index = bytearray()
    records = bytearray()
    cur: int = rec_off
    key: int
    for key in keys:
        w, h, rgba = glyphs[key]
        if len(rgba) != w * h * 4:
            raise ValueError("rgba length")
        index += struct.pack("<II", key, cur)
        records += struct.pack("<IhhHH", key, 0, 0, w, h)
        records += rgba
        cur += 12 + w * h * 4
    header = struct.pack(
        "<10I",
        GLY1_MAGIC,
        GLY1_VERSION,
        count,
        height,
        letter_shim,
        word_shim,
        0,
        0,
        index_off,
        0,
    )
    return bytes(header) + bytes(index) + bytes(records)


class GlyphMapTests(unittest.TestCase):
    def test_set_get_ascii_range(self) -> None:
        m = GlyphMap()
        self.assertEqual(m.set(ord(" "), 1), 0)
        self.assertEqual(m.get(ord(" ")), 1)
        self.assertEqual(m.set(ord("A"), 34), 0)
        self.assertEqual(m.get(ord("A")), 34)
        self.assertEqual(m.set(31, 1), -1)
        self.assertEqual(m.set(127, 1), -1)
        self.assertEqual(m.get(31), 0)

    def test_clear(self) -> None:
        m = GlyphMap()
        m.set(ord("A"), 34)
        m.clear()
        self.assertEqual(m.get(ord("A")), 0)
        self.assertEqual(len(m.idx), TA_GLYPH_N)


class GlyphBinLoaderTests(unittest.TestCase):
    def test_space_and_letter_are_bitmap_shapes(self) -> None:
        rgba = bytes(
            [
                0xFF,
                0xFF,
                0xFF,
                0xFF,  # opaque -> a2=3 white
                0x00,
                0x00,
                0x00,
                0x00,  # hole
                0xFF,
                0xFF,
                0xFF,
                0x40,  # a=64 -> a2=1
                0xFF,
                0xFF,
                0xFF,
                0xC0,  # a=192 -> a2=3
            ]
        )
        blob = _glyph_bin_gly1_bytes({ord("A"): (2, 2, rgba)}, word_shim=3)
        gb = GlyphBin()
        self.assertEqual(gb.load_bytes(blob), 0)
        self.assertEqual(gb.ready, 1)
        space = gb.glyphs[0]
        self.assertIsInstance(space, BitMapShape)
        self.assertIsInstance(space, Shape)
        self.assertEqual(space.tag, BitMapShape.enum_value)
        self.assertEqual((space.w, space.h), (3, 1))
        assert space.pixels is not None
        self.assertEqual(space.pixels, [TA_PACK66_TRANSPARENT] * 3)
        self.assertEqual(gb.map.get(ord(" ")), 1)
        a_gi = ord("A") - 32
        letter = gb.glyphs[a_gi]
        self.assertIsInstance(letter, BitMapShape)
        self.assertEqual((letter.w, letter.h), (2, 2))
        self.assertEqual(gb.map.get(ord("A")), 1 + a_gi)
        assert letter.pixels is not None
        self.assertEqual(unpack66(letter.pixels[0]), (0x3F, 0x3F, 0x3F, 3))
        self.assertEqual(letter.pixels[1], TA_PACK66_TRANSPARENT)
        self.assertEqual(unpack66(letter.pixels[2]), (0x3F, 0x3F, 0x3F, 1))
        self.assertEqual(unpack66(letter.pixels[3]), (0x3F, 0x3F, 0x3F, 3))
        self.assertEqual(gb.text_h, 2)
        self.assertEqual(gb.kern[0], 0)
        self.assertEqual(gb.kern[1], 1)

    def test_table_idxs_are_one_plus_ascii_minus_32(self) -> None:
        rgba = bytes([0xFF, 0xFF, 0xFF, 0xFF] * 1)
        blob = _glyph_bin_gly1_bytes({ord("A"): (1, 1, rgba)})
        gb = GlyphBin()
        self.assertEqual(gb.load_bytes(blob), 0)
        table = gb.table()
        self.assertIs(table[1], gb.glyphs[0])
        self.assertIs(table[1 + (ord("A") - 32)], gb.glyphs[ord("A") - 32])
        self.assertEqual(set(table.keys()), {1, 1 + (ord("A") - 32)})

    def test_loaded_glyph_uses_bitmap_update_draw(self) -> None:
        rgba = bytes([0xFF, 0xFF, 0xFF, 0xFF] * 1)
        gb = GlyphBin()
        self.assertEqual(gb.load_bytes(_glyph_bin_gly1_bytes({ord("B"): (1, 1, rgba)})), 0)
        g = gb.glyphs[ord("B") - 32]
        g.dirty = 1
        self.assertIsNone(g.update(0))
        self.assertEqual(g.dirty, 0)
        g.dirty = 1
        self.assertIsNone(g.draw())
        self.assertEqual(g.dirty, 0)

    def test_a2_from_u8_matches_pack66(self) -> None:
        self.assertEqual(pack66_a2_from_u8(0), 0)
        self.assertEqual(pack66_a2_from_u8(31), 0)
        self.assertEqual(pack66_a2_from_u8(32), 1)
        self.assertEqual(pack66_a2_from_u8(96), 2)
        self.assertEqual(pack66_a2_from_u8(192), 3)
        self.assertEqual(pack66_rgba(0x3F, 0x3F, 0x3F, 3) >> 24, 3)

    def test_bad_magic_fails(self) -> None:
        blob = bytearray(_glyph_bin_gly1_bytes({ord("A"): (1, 1, bytes(4))}))
        blob[0:4] = b"NOPE"
        gb = GlyphBin()
        self.assertEqual(gb.load_bytes(bytes(blob)), -1)
        self.assertEqual(gb.ready, 0)

    def test_short_file_fails(self) -> None:
        gb = GlyphBin()
        self.assertEqual(gb.load_bytes(b"GLY1"), -1)

    def test_missing_path_fails(self) -> None:
        gb = GlyphBin()
        self.assertEqual(gb.load("/no/such/glyphs.bin"), -1)

    def test_firmware_glyphs_bin_loads_as_bitmaps(self) -> None:
        self.assertTrue(_glyph_bin_FW_GLYPHS.is_file(), f"missing {_glyph_bin_FW_GLYPHS}")
        gb = GlyphBin()
        self.assertEqual(gb.load(_glyph_bin_FW_GLYPHS), 0)
        self.assertEqual(gb.ready, 1)
        self.assertEqual(gb.map.get(ord(" ")), 1)
        self.assertIsInstance(gb.glyphs[0], BitMapShape)
        a = gb.glyphs[ord("A") - 32]
        self.assertIsInstance(a, BitMapShape)
        self.assertGreater(a.w, 0)
        self.assertGreater(a.h, 0)
        assert a.pixels is not None
        self.assertEqual(len(a.pixels), a.w * a.h)
        self.assertGreater(gb.text_h, 0)
        table = gb.table()
        self.assertEqual(table[1].w, gb.glyphs[0].w)
        self.assertIn(1 + (ord("A") - 32), table)


if __name__ == "__main__":
    unittest.main()
