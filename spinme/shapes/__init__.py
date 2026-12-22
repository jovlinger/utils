"""Python IR for spinme shapes: classes emit isomorphic C (zero runtime).

Library layer (this package) stays separate from application UI. Hierarchy:
ContentShape (local pixmap bake) vs XYShape (absolute panel place; paint 2b).
Live objects are 10-bit idx table slots (TA_SHAPE_MAX = TA_SD_SLOTS = 1024),
not PyObjects.

Python update(self, time_millis) / draw(self) / any_dirty() /
paint_local() / paint_screen() / clear_dirty() own behavior.
C emitters live in emitters_c.py and are loaded onto classes as update_c /
draw_c / dirty_c / paint_local_c / paint_screen_c / clear_dirty_c.
Every shape class is recorded in one global list, shape_classes.
The generator writes one switch case per shape class from that list.
update_all and draw_all call update and draw once on each shape stored
in the shape table. is_dirty(shape) reports whether that shape, or a
child it contains, is dirty.
C library:
shapes/lib/ta_shape_dispatch.c (shape_table_set / shape_table_get /
shapepack_foldl / ta_shape_paint). ir_content_reject_xy_tag rejects
XY-in-L2R in generated C. Target paint: 2a local bake, 2b XY screen,
then clear dirty (shapes.xy.paint).
"""

from .bitmap import BitMapShape
from .shape import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_BITMAP,
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_RECOLOR,
    TA_SHAPE_TAG_SWAP,
    TA_SHAPE_TAG_T2B,
    TA_SHAPE_TAG_VIEWPORT,
    TA_SHAPE_TAG_XY,
    TA_SWAP_MAX,
)
from .glyph_bin import GlyphBin, GlyphMap
from .l2r import L2RShape
from .recolor import RecolorShape
from .shape import (
    ContentShape,
    Shape,
    XYShapeBase,
    draw_all,
    is_dirty,
    require_content_child,
    shape_table_clear,
    shape_table_get,
    shape_table_set,
    update_all,
)
from .swap import SwapShape
from .t2b import T2BShape
from .viewport import ViewportMotion, ViewportShape
from .xy import paint, paint_one
from .xy import XYShape

__all__ = [
    "BitMapShape",
    "ContentShape",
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
    "TA_SHAPE_TAG_XY",
    "TA_SWAP_MAX",
    "Shape",
    "ViewportMotion",
    "ViewportShape",
    "XYShape",
    "XYShapeBase",
    "paint",
    "paint_one",
    "draw_all",
    "is_dirty",
    "require_content_child",
    "shape_table_clear",
    "shape_table_get",
    "shape_table_set",
    "update_all",
]
