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
from typing import ClassVar, List, Optional

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_XY,
)
from .shape import (
    ContentShape,
    XYShapeBase,
    content_child_any_dirty,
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
            "    uint8_t tag;           /* TA_SHAPE_TAG_XY = 7; "
            "Class.enum_value */\n"
            "    uint8_t dirty;\n"
            "    int16_t x;             /* panel origin */\n"
            "    int16_t y;\n"
            "    uint16_t w;\n"
            "    uint16_t h;\n"
            "    ta_pack66_t *pixels;   /* optional; share stub may alias "
            "child */\n"
            "    unsigned child_idx;    /* 10-bit ContentShape idx */\n"
            "    uint8_t share_child_pixmap; /* stub: 1 aliases child "
            "pixels */\n"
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


from .emitters_c import install_xy  # noqa: E402

install_xy(XYShape)
XYShape.register(XYShape)
