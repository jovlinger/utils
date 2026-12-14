"""pack66 pixel word -- Python mirror of host/shape/ta_uilayout.h / ta_uilayout.c.

pack66 word: R6 | G6<<8 | B6<<16 | A2<<24.
"""

from __future__ import annotations

from typing import Tuple

TA_PACK66_A2_SHIFT: int = 24
TA_PACK66_TRANSPARENT: int = 0
TA_PACK66_A2_WEIGHT_MAX: int = 4


def pack66_a2_weight(a2: int) -> int:
    a = a2 & 3
    if a >= 3:
        return TA_PACK66_A2_WEIGHT_MAX
    return a


def pack66_a2_from_weight(w4: int) -> int:
    if w4 == 0:
        return 0
    if w4 == 1:
        return 1
    if w4 == 2:
        return 2
    return 3


def pack66_a2_from_u8(alpha8: int) -> int:
    if alpha8 >= 192:
        return 3
    if alpha8 >= 96:
        return 2
    if alpha8 >= 32:
        return 1
    return 0


def pack66_rgba(r6: int, g6: int, b6: int, a2: int) -> int:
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
    a2 = (px >> TA_PACK66_A2_SHIFT) & 3
    if a2 == 0:
        return 0, 0, 0, 0
    r6 = px & 0x3F
    g6 = (px >> 8) & 0x3F
    b6 = (px >> 16) & 0x3F
    return r6, g6, b6, a2