"""Target paint assembly: 2a local bake, 2b XY screen, then clear dirty.

Python SoT for the glass-path name `paint` (legacy per-class `draw` still
clears dirty in one step for older IR tests). C twins:
  ContentShape_paint_local_dispatch  -- 2a
  XYShape_paint_screen_dispatch      -- 2b
  Shape_clear_dirty_dispatch         -- after 2b
  ta_shape_paint                     -- one XY root through 2a/2b/clear

Does not touch host/tests or DRAW_CORE (cutover is a later WI).
"""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

from .shape import Shape, XYShapeBase
from .xy import XYShape

# Glass write: x, y, w, h, content child_idx. Python test sink only.
PaintPush = Tuple[int, int, int, int, int]


def paint(
    roots: Sequence[XYShape],
    pushes: Optional[List[PaintPush]] = None,
) -> List[PaintPush]:
    """Paint XY roots: 2a local pixmaps, 2b screen, then clear dirty.

    2a stays dirty and never composites to glass. 2b is XYShape-only.
    ContentShape roots are rejected by construction (type is XYShape).
    """
    out: List[PaintPush]
    if pushes is None:
        out = []
    else:
        out = pushes
    root: XYShape
    for root in roots:
        XYShapeBase.dispatch_paint_local(root)
    for root in roots:
        XYShapeBase.dispatch_paint_screen(root, out)
    for root in roots:
        XYShapeBase.dispatch_clear_dirty(root)
    return out


def paint_one(
    root: XYShape, pushes: Optional[List[PaintPush]] = None
) -> List[PaintPush]:
    """C ta_shape_paint analog: one XY root."""
    _ = Shape
    return paint((root,), pushes)
