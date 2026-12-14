"""Python IR for spinme shapes: classes emit isomorphic C (zero runtime).

Library layer (this package) stays separate from application UI. Iteration 1
exemplar is ViewportShape. Live objects are 10-bit idx table slots
(TA_SHAPE_MAX = TA_SD_SLOTS = 1024), not PyObjects.

Python update(self, time_millis) / draw(self) own behavior. C emitters live
in emitters_c.py and are loaded onto classes as update_c / draw_c.
Shape.walk_registered emits core update/draw dispatch switches; C library
wrappers are shapes/lib/ta_shape_dispatch.c (ta_shape_update / ta_shape_draw).
"""

from .bitmap import BitMapShape
from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_BITMAP,
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_RECOLOR,
    TA_SHAPE_TAG_SWAP,
    TA_SHAPE_TAG_T2B,
    TA_SHAPE_TAG_VIEWPORT,
    TA_SWAP_MAX,
)
from .glyph_bin import GlyphBin, GlyphMap
from .l2r import L2RShape
from .recolor import RecolorShape
from .shape import Shape
from .swap import SwapShape
from .t2b import T2BShape
from .viewport import ViewportMotion, ViewportShape

__all__ = [
    "BitMapShape",
    "GlyphBin",
    "GlyphMap",
    "L2RShape",
    "RecolorShape",
    "SwapShape",
    "T2BShape",
    "TA_SD_SLOTS",
    "TA_SHAPE_MAX",
    "TA_SHAPE_TAG_BITMAP",
    "TA_SHAPE_TAG_L2R",
    "TA_SHAPE_TAG_RECOLOR",
    "TA_SHAPE_TAG_SWAP",
    "TA_SHAPE_TAG_T2B",
    "TA_SHAPE_TAG_VIEWPORT",
    "TA_SWAP_MAX",
    "Shape",
    "ViewportMotion",
    "ViewportShape",
]
