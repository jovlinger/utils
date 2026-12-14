"""Glyph/bitmap library objects -- layer 2 static assets as BitMapShape.

Thin loader over the existing firmware GLY1 glyphs.bin format
(host/shape/ta_glyph_bin.c, firmware/.../include/glyph_file.h). Does not
invent a Python glyph format. Each ascii 32..126 slot is a BitMapShape
(tag BITMAP); table idxs 1..95 match C ta_glyph_bin_load.

Name mangling (1:1 with the C loader, not a new shape tag):
  Python GlyphBin            <->  C ta_glyph_bin_t
  Python GlyphMap            <->  C ta_glyph_map_t
  Python GlyphBin.glyphs[i]  <->  C gb->glyphs[i] (ta_shape_bitmap_t)
  Python GlyphBin.load       <->  C ta_glyph_bin_load
  Python GlyphBin.reset      <->  C ta_glyph_bin_reset

Loaded glyphs reuse BitMapShape.update/draw; this module has no emitters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Union

from .bitmap import BitMapShape
from .pack66 import TA_PACK66_TRANSPARENT, pack66_a2_from_u8, pack66_rgba

# C: magic 0x31594c47u ('GLY1' LE), ver == 1. glyph_file.h.
GLY1_MAGIC: int = 0x31594C47
GLY1_VERSION: int = 1
TA_GLYPH_ASCII0: int = 32
TA_GLYPH_ASCII1: int = 126
TA_GLYPH_N: int = 95  # 32..126 inclusive


def _rd32(buf: bytes, off: int) -> int:
    return int.from_bytes(buf[off : off + 4], "little")


def _rd16(buf: bytes, off: int) -> int:
    return int.from_bytes(buf[off : off + 2], "little")


def _empty_glyphs() -> List[BitMapShape]:
    return [BitMapShape() for _ in range(TA_GLYPH_N)]


def _empty_map_idx() -> List[int]:
    return [0] * TA_GLYPH_N


def _empty_kern() -> List[int]:
    return [0] * TA_GLYPH_N


@dataclass
class GlyphMap:
    """Python IR glyph map. C: ta_glyph_map_t (unsigned idx[95])."""

    idx: List[int] = field(default_factory=_empty_map_idx)

    def clear(self) -> None:
        self.idx = [0] * TA_GLYPH_N

    def set(self, ch: int, shape_idx: int) -> int:
        """1:1 ta_glyph_map_set. ch is ascii code. 0 or -1."""
        if ch < TA_GLYPH_ASCII0 or ch > TA_GLYPH_ASCII1:
            return -1
        i: int = ch - TA_GLYPH_ASCII0
        self.idx[i] = int(shape_idx)
        return 0

    def get(self, ch: int) -> int:
        if ch < TA_GLYPH_ASCII0 or ch > TA_GLYPH_ASCII1:
            return 0
        return int(self.idx[ch - TA_GLYPH_ASCII0])


@dataclass
class GlyphBin:
    """Library of static glyph BitMapShape objects. C: ta_glyph_bin_t.

    glyphs[0] is ascii 32 (space shim); glyphs[k] is ascii 32+k.
    Shape table idxs are 1..95 (1 + ascii-32), matching C locked slots.
    """

    glyphs: List[BitMapShape] = field(default_factory=_empty_glyphs)
    map: GlyphMap = field(default_factory=GlyphMap)
    kern: List[int] = field(default_factory=_empty_kern)
    text_h: int = 0
    word_shim_w: int = 0
    ready: int = 0

    def reset(self) -> None:
        """1:1 ta_glyph_bin_reset (drops pixel lists with the BitMapShapes)."""
        self.glyphs = _empty_glyphs()
        self.map = GlyphMap()
        self.kern = _empty_kern()
        self.text_h = 0
        self.word_shim_w = 0
        self.ready = 0

    def table(self) -> Dict[int, BitMapShape]:
        """Installed BitMapShape objects keyed by 10-bit table idx 1..95."""
        out: Dict[int, BitMapShape] = {}
        i: int
        for i, g in enumerate(self.glyphs):
            if self.map.idx[i] != 0:
                out[1 + i] = g
        return out

    def load(self, path: Union[str, Path]) -> int:
        """1:1 ta_glyph_bin_load. Read GLY1 from path. 0 or -1."""
        try:
            data: bytes = Path(path).read_bytes()
        except OSError:
            return -1
        return self.load_bytes(data)

    def load_bytes(self, file: bytes) -> int:
        """Parse GLY1 bytes. Same layout as ta_glyph_bin_load. 0 or -1."""
        self.reset()
        if len(file) < 40:
            return -1
        magic: int = _rd32(file, 0)
        ver: int = _rd32(file, 4)
        count: int = _rd32(file, 8)
        height: int = _rd32(file, 12)
        letter_shim: int = _rd32(file, 16)
        word_shim: int = _rd32(file, 20)
        index_off: int = _rd32(file, 32)
        if (
            magic != GLY1_MAGIC
            or ver != GLY1_VERSION
            or count == 0
            or index_off + count * 8 > len(file)
        ):
            return -1

        i: int
        for i in range(TA_GLYPH_N):
            self.kern[i] = int(letter_shim) & 0xFF
            if self.kern[i] >= 128:
                self.kern[i] -= 256
        self.kern[0] = 0
        self.word_shim_w = int(word_shim) & 0xFFFF
        self.text_h = 0
        self.map.clear()

        # Space: transparent word shim. C installs at table idx 1.
        sw: int = self.word_shim_w if self.word_shim_w > 0 else 1
        space: BitMapShape = BitMapShape(
            w=sw,
            h=1,
            pixels=[TA_PACK66_TRANSPARENT] * sw,
        )
        self.glyphs[0] = space
        if self.map.set(ord(" "), 1) != 0:
            self.reset()
            return -1

        for i in range(int(count)):
            key: int = _rd32(file, index_off + i * 8)
            off: int = _rd32(file, index_off + i * 8 + 4)
            if key < 33 or key > TA_GLYPH_ASCII1 or off + 12 > len(file):
                continue
            w: int = _rd16(file, off + 8)
            h: int = _rd16(file, off + 10)
            if off + 12 + w * h * 4 > len(file):
                continue
            rgba: bytes = file[off + 12 : off + 12 + w * h * 4]
            px: List[int] = []
            k: int
            for k in range(w * h):
                a: int = rgba[k * 4 + 3]
                a2: int = pack66_a2_from_u8(a)
                if a2 == 0:
                    px.append(TA_PACK66_TRANSPARENT)
                else:
                    px.append(pack66_rgba(0x3F, 0x3F, 0x3F, a2))
            gi: int = int(key) - TA_GLYPH_ASCII0
            g: BitMapShape = BitMapShape(w=w, h=h, pixels=px)
            self.glyphs[gi] = g
            if h > self.text_h:
                self.text_h = h
            if self.map.set(int(key), 1 + gi) != 0:
                self.reset()
                return -1

        if self.text_h == 0:
            self.text_h = int(height) & 0xFFFF
        self.ready = 1
        return 0
