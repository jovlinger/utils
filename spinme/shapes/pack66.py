"""pack66 pixel word -- Python mirror of host/shape/ta_uilayout.h / ta_uilayout.c.

One pixel of a shape pixmap is one 32-bit pack66 word:

  R6 | G6<<8 | B6<<16 | A2<<24

Red, green, and blue each use 6 bits (0..63). Alpha uses 2 bits, a2.
The word 0 is the only transparent hole: red, green, blue, and a2 are
all zero. Alpha a2 of 1, 2, and 3 means 25%, 50%, and 100% source-over
when this pixel is drawn over another pixel. A word with a2 of 0 and a
nonzero color is clamped additive blending, which is separate from the
transparent hole.

Each function below has a C twin with the same behavior:
  pack66_a2_weight       <-> ta_pack66_a2_weight
  pack66_a2_from_weight  <-> ta_pack66_a2_from_weight
  pack66_a2_from_u8      <-> ta_pack66_a2_from_u8
  pack66_rgba            <-> ta_pack66_rgba
  unpack66               <-> ta_unpack66

The review guide, FC 1, gives the bit positions, the unused bits, and
the alpha conversion tables.
"""

from __future__ import annotations

from typing import Tuple

# Bit position of the 2-bit alpha field inside the pack66 word.
TA_PACK66_A2_SHIFT: int = 24
# The transparent hole: the whole word is 0.
TA_PACK66_TRANSPARENT: int = 0
# Blend weight is counted in quarters. 4 quarters is fully opaque.
TA_PACK66_A2_WEIGHT_MAX: int = 4


def pack66_a2_weight(a2: int) -> int:
    """Blend weight of a2, in quarters, for source-over blending.

    a2 0, 1, and 2 have weight 0, 1, and 2. a2 3 is opaque and has
    weight 4, which is TA_PACK66_A2_WEIGHT_MAX.
    """
    a = a2 & 3
    if a >= 3:
        return TA_PACK66_A2_WEIGHT_MAX
    return a


def pack66_a2_from_weight(w4: int) -> int:
    """a2 value for a blend weight counted in quarters.

    Weight 0, 1, and 2 give a2 0, 1, and 2. Weight 3 or more gives a2 3.
    """
    if w4 == 0:
        return 0
    if w4 == 1:
        return 1
    if w4 == 2:
        return 2
    return 3


def pack66_a2_from_u8(alpha8: int) -> int:
    """Quantize 8-bit coverage, 0..255, to the nearest a2 level.

    The levels are 0%, 25%, 50%, and 100%, stored as a2 0, 1, 2, and 3.
    """
    if alpha8 >= 192:
        return 3
    if alpha8 >= 96:
        return 2
    if alpha8 >= 32:
        return 1
    return 0


def pack66_rgba(r6: int, g6: int, b6: int, a2: int) -> int:
    """Pack 6-bit red, green, and blue and 2-bit alpha into one pack66 word.

    Each channel is masked to its field width before it is shifted into
    place. When all four channels are zero, the result is the transparent
    hole, TA_PACK66_TRANSPARENT.
    """
    if (
        (a2 & 3) == 0
        and (r6 & 0x3F) == 0
        and (g6 & 0x3F) == 0
        and (b6 & 0x3F) == 0
    ):
        return TA_PACK66_TRANSPARENT
    return (
        (r6 & 0x3F)
        | ((g6 & 0x3F) << 8)
        | ((b6 & 0x3F) << 16)
        | ((a2 & 3) << TA_PACK66_A2_SHIFT)
    )


def unpack66(px: int) -> Tuple[int, int, int, int]:
    """Read red, green, blue, and a2 out of one pack66 word.

    When a2 is 0, the result is (0, 0, 0, 0), including for a word whose
    stored color is nonzero.
    """
    a2 = (px >> TA_PACK66_A2_SHIFT) & 3
    if a2 == 0:
        return 0, 0, 0, 0
    r6 = px & 0x3F
    g6 = (px >> 8) & 0x3F
    b6 = (px >> 16) & 0x3F
    return r6, g6, b6, a2
