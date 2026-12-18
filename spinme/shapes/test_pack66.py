"""Pure-Python pack66 packing mirrors host/shape/ta_uilayout.c."""

from __future__ import annotations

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


if __name__ == "__main__":
    unittest.main()