"""XYShape -- Python IR absolute panel place (paint 2b only).

Name mangling (1:1):
  Python XYShape            <->  C XYShape_struct
  Python XYShape.enum_value <->  C TA_SHAPE_TAG_XY = 7
                                   (IR tag; not TA_SD_TAG_XY = 3)
  Python XYShape.update     <->  C XYShape_update
  Python XYShape.draw       <->  C XYShape_draw
  Python XYShape.update_c   <->  C emitter in emitters_c.py
  Python XYShape.draw_c     <->  C emitter in emitters_c.py

Target: x,y + exactly one ContentShape child. Cannot nest in
L2R/Viewport/T2B/Recolor/Swap. Only XYShapes reach paint 2b screen.

Foreshadow: XY may share the child's pixmap (share_child_pixmap stub)
to avoid a duplicate buffer. Optional; not required for this WI.

Dirty is a shape field: cleared on update entry; draw clears dirty at
end of draw phase. Target 1.5 query: own place bit (coord moves) OR the
one ContentShape child (docs "no own bit" is the content channel; the
field still exists so update can mark a move).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Optional, Sequence, Tuple

from .shape import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_XY,
)
from .shape import (
    ContentShape,
    XYShapeBase,
    content_child_any_dirty,
    content_child_clear_dirty,
    content_child_paint_local,
    require_content_child,
)


@dataclass
class XYShape(XYShapeBase):
    """Python IR XY. C: XYShape_struct.

    Absolute place on the panel. child_idx is a 10-bit ContentShape slot.
    Slot identity is a 10-bit idx into TA_SHAPE_MAX / TA_SD_SLOTS, not a
    PyObject.
    """

    enum_value: ClassVar[int] = TA_SHAPE_TAG_XY
    c_struct_name: ClassVar[str] = "XYShape_struct"
    c_update_name: ClassVar[str] = "XYShape_update"
    c_draw_name: ClassVar[str] = "XYShape_draw"
    c_dirty_name: ClassVar[str] = "XYShape_dirty"
    c_paint_local_name: ClassVar[str] = "XYShape_paint_local"
    c_paint_screen_name: ClassVar[str] = "XYShape_paint_screen"
    c_clear_dirty_name: ClassVar[str] = "XYShape_clear_dirty"

    tag: int = TA_SHAPE_TAG_XY
    dirty: int = 0
    x: int = 0  # C int16_t x; panel origin
    y: int = 0  # C int16_t y
    w: int = 0
    h: int = 0
    pixels: Optional[List[int]] = field(default=None)
    child_idx: int = 0  # 10-bit idx; exactly one ContentShape child
    # Foreshadow stub: 1 aliases child pixels instead of a duplicate buffer.
    share_child_pixmap: int = 0

    def struct_c(self) -> str:
        """Emit XYShape_struct -- 1:1 with this class."""
        return (
            "/* XYShape_struct -- 1:1 Python XYShape.\n"
            " * Absolute panel place. Only XYShapes reach paint 2b screen.\n"
            " * IR tag TA_SHAPE_TAG_XY=7; not TA_SD_TAG_XY=3 (sd table).\n"
            " * Cannot nest in L2R/Viewport/T2B/Recolor/Swap.\n"
            " * Foreshadow: share_child_pixmap aliases the ContentShape child\n"
            " * pixmap (optional stub; not required to paint).\n"
            f" * Table slot: 10-bit idx, TA_SHAPE_MAX={TA_SHAPE_MAX} "
            f"TA_SD_SLOTS={TA_SD_SLOTS}.\n"
            " */\n"
            "typedef struct XYShape_struct {\n"
            "    /* TA_SHAPE_TAG_XY = 7; Class.enum_value */\n"
            "    uint8_t tag;\n"
            "    uint8_t dirty;\n"
            "    /* panel origin */\n"
            "    int16_t x;\n"
            "    int16_t y;\n"
            "    uint16_t w;\n"
            "    uint16_t h;\n"
            "    /* optional; share stub may alias child */\n"
            "    ta_pack66_t *pixels;\n"
            "    /* 10-bit ContentShape idx */\n"
            "    unsigned child_idx;\n"
            "    /* stub: 1 aliases child pixels */\n"
            "    uint8_t share_child_pixmap;\n"
            "} XYShape_struct;\n"
        )

    def set_content_child(self, child: ContentShape, idx: int) -> None:
        """Bind the one ContentShape child. Raises TypeError on XYShape."""
        require_content_child(child, "XYShape")
        self.child_idx = int(idx)
        if int(self.share_child_pixmap) != 0:
            self.pixels = getattr(child, "pixels", None)
            self.w = int(getattr(child, "w", 0))
            self.h = int(getattr(child, "h", 0))

    def update(self, time_millis: int) -> None:
        """Coords are static until an app rewrite; clear dirty on entry."""
        _ = time_millis
        self.dirty = 0

    def draw(self) -> None:
        """Stub paint 2b. Clears dirty at end of draw phase."""
        self.dirty = 0

    def any_dirty(self) -> int:
        """Place bit (coord move) or the one ContentShape child."""
        if int(self.dirty):
            return 1
        return content_child_any_dirty(self.child_idx)

    def paint_local(self) -> None:
        """Paint 2a: bake the ContentShape child. XY has no local glass."""
        if not int(self.any_dirty()):
            return
        content_child_paint_local(self.child_idx)

    def paint_screen(
        self, pushes: List[Tuple[int, int, int, int, int]]
    ) -> None:
        """Paint 2b: one glass write of this XY place. Stay dirty."""
        if not int(self.any_dirty()):
            return
        self.screen_hits = int(getattr(self, "screen_hits", 0)) + 1
        pushes.append(
            (int(self.x), int(self.y), int(self.w), int(self.h), int(self.child_idx))
        )

    def clear_dirty(self) -> None:
        content_child_clear_dirty(self.child_idx)
        self.dirty = 0


from .emitters_c import install_xy  # noqa: E402

install_xy(XYShape)
XYShape.register(XYShape)


# Target paint assembly: 2a local bake, 2b XY screen, then clear dirty.
# C twins:
#   ContentShape_paint_local_dispatch  -- 2a
#   XYShape_paint_screen_dispatch      -- 2b
#   Shape_clear_dirty_dispatch         -- after 2b
#   ta_shape_paint                     -- one XY root through 2a/2b/clear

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
    return paint((root,), pushes)
