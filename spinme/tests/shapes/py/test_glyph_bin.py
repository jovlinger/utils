"""Pure-Python tests for GlyphBin GLY1 loader -> BitMapShape objects.

Does not touch spinme/host/tests (frozen C/golden regression gate).
Does not rewrite glyphs.bin: fixtures are valid GLY1 (glyph_file.h).
"""

from __future__ import annotations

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

_FW_GLYPHS: Path = (
    Path(__file__).resolve().parents[1]
    / "firmware"
    / "waveshare-knob-touch-lcd-1.8"
    / "glyphs.bin"
)


def _gly1_bytes(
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
        blob = _gly1_bytes({ord("A"): (2, 2, rgba)}, word_shim=3)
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
        blob = _gly1_bytes({ord("A"): (1, 1, rgba)})
        gb = GlyphBin()
        self.assertEqual(gb.load_bytes(blob), 0)
        table = gb.table()
        self.assertIs(table[1], gb.glyphs[0])
        self.assertIs(table[1 + (ord("A") - 32)], gb.glyphs[ord("A") - 32])
        self.assertEqual(set(table.keys()), {1, 1 + (ord("A") - 32)})

    def test_loaded_glyph_uses_bitmap_update_draw(self) -> None:
        rgba = bytes([0xFF, 0xFF, 0xFF, 0xFF] * 1)
        gb = GlyphBin()
        self.assertEqual(gb.load_bytes(_gly1_bytes({ord("B"): (1, 1, rgba)})), 0)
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
        blob = bytearray(_gly1_bytes({ord("A"): (1, 1, bytes(4))}))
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
        self.assertTrue(_FW_GLYPHS.is_file(), f"missing {_FW_GLYPHS}")
        gb = GlyphBin()
        self.assertEqual(gb.load(_FW_GLYPHS), 0)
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
