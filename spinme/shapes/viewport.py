"""ViewportShape -- Iteration 1 Python IR exemplar.

Name mangling (1:1):
  Python ViewportShape            <->  C ViewportShape_struct
                                       (prefix twins ta_shape_viewport_t)
  Python ViewportShape.enum_value <->  C TA_SHAPE_TAG_VIEWPORT = 3
                                       (switch case / tag)
  Python ViewportShape.update     <->  C ViewportShape_update
  Python ViewportShape.draw       <->  C ViewportShape_draw (bbox skip stub)
  Python ViewportShape.update_c   <->  C emitter in emitters_c.py
  Python ViewportShape.draw_c     <->  C emitter in emitters_c.py

Product title scroll today lives on ta_ws_update_ctx (now_ms / scroll_ms /
scroll_step_px) and writes ta_shape_viewport_t.ox:
    ox = ((now_ms / scroll_ms) * step) % (content_w + TA_PHASE1_SCROLL_GAP)
IR illustration (Body): motion=LEFT2RIGHT, millisperpix=140 -- those fields
are on ViewportShape_struct so the emitted procedure can cast and read them.
millisperpix maps to product scroll_ms/step (ms per 1px of ox). Product
defaults are 40/2 = 20; the Body fixture uses 140.

Dirty is a shape field: cleared on update entry, set if ox changed, cleared
at end of draw. update does not return dirty/bool.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Mapping, Optional

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_VIEWPORT,
)
from .shape import (
    ContentShape,
    Shape,
    content_child_any_dirty,
    content_child_clear_dirty,
    content_child_paint_local,
    require_content_child,
)


class ViewportMotion:
    """Scroll axis read by ViewportShape.update / update_c.

    C enum ViewportMotion. Product TITLE is LEFT2RIGHT (ox increases),
    matching TA_WS_UPD_TITLE_SCROLL over a title L2R child. TOP2BOTTOM
    would be oy; not used by product title.
    """

    NONE: int = 0
    LEFT2RIGHT: int = 1


@dataclass
class ViewportShape(ContentShape):
    """Python IR Viewport. C: ViewportShape_struct.

    Prefix fields pack like ta_shape_viewport_t (host/shape/ta_viewport.h).
    IR extras motion / millisperpix map product ta_ws_update_ctx scroll
    (not yet members of the C hand twin). Slot identity is a 10-bit idx
    into TA_SHAPE_MAX / TA_SD_SLOTS, not a PyObject.
    """

    enum_value: ClassVar[int] = TA_SHAPE_TAG_VIEWPORT
    c_struct_name: ClassVar[str] = "ViewportShape_struct"
    c_update_name: ClassVar[str] = "ViewportShape_update"
    c_draw_name: ClassVar[str] = "ViewportShape_draw"
    c_dirty_name: ClassVar[str] = "ViewportShape_dirty"
    c_paint_local_name: ClassVar[str] = "ViewportShape_paint_local"
    c_paint_screen_name: ClassVar[str] = "ViewportShape_paint_screen"
    c_clear_dirty_name: ClassVar[str] = "ViewportShape_clear_dirty"

    # -- ta_shape_viewport_t prefix (packing spirit) --
    tag: int = TA_SHAPE_TAG_VIEWPORT
    dirty: int = 0
    w: int = 0  # window width; C uint16_t w
    h: int = 0  # C uint16_t h
    pixels: Optional[object] = None  # C: ta_pack66_t *; table-owned, not PyObject
    child_idx: int = 0  # 10-bit idx; C unsigned child_idx
    ox: int = 0  # C int16_t ox
    oy: int = 0  # C int16_t oy
    # -- IR extras (product analog: ta_ws_update_ctx scroll_ms / step) --
    motion: int = ViewportMotion.LEFT2RIGHT
    millisperpix: int = 140

    def struct_c(self) -> str:
        """Emit ViewportShape_struct -- 1:1 with this class."""
        return (
            "/* ViewportShape_struct -- 1:1 Python ViewportShape.\n"
            " * Prefix twins ta_shape_viewport_t (host/shape/ta_viewport.h).\n"
            " * IR extras motion/millisperpix map product title scroll on\n"
            " * ta_ws_update_ctx (scroll_ms, scroll_step_px, now_ms).\n"
            f" * Table slot: 10-bit idx, TA_SHAPE_MAX={TA_SHAPE_MAX} "
            f"TA_SD_SLOTS={TA_SD_SLOTS}.\n"
            " */\n"
            "typedef struct ViewportShape_struct {\n"
            "    /* TA_SHAPE_TAG_VIEWPORT = 3; Class.enum_value */\n"
            "    uint8_t tag;\n"
            "    uint8_t dirty;\n"
            "    /* window width */\n"
            "    uint16_t w;\n"
            "    uint16_t h;\n"
            "    /* window bake target; table-owned */\n"
            "    ta_pack66_t *pixels;\n"
            "    /* 10-bit ContentShape idx; TA_SD_REF_BITS */\n"
            "    unsigned child_idx;\n"
            "    int16_t ox;\n"
            "    int16_t oy;\n"
            "    /* IR; LEFT2RIGHT = product title ox */\n"
            "    uint8_t motion;\n"
            "    /* IR; product analog scroll_ms/scroll_step_px */\n"
            "    uint32_t millisperpix;\n"
            "} ViewportShape_struct;\n"
        )

    def check_content_child(self, table: Mapping[int, object]) -> None:
        """Type-check child_idx. Raises TypeError if the child is XYShape."""
        ch: Optional[object] = table.get(int(self.child_idx))
        if isinstance(ch, Shape):
            require_content_child(ch, "Viewport")

    def set_content_child(self, child: ContentShape, idx: int) -> None:
        """Bind the ContentShape child. Raises TypeError on XYShape."""
        require_content_child(child, "Viewport")
        self.child_idx = int(idx)

    def update(self, time_millis: int) -> None:
        """Advance ox from time_millis. Dirty field, no bool return.

        Clears dirty on entry. Sets dirty if ox changes. Same now => quiet.
        """
        self.dirty = 0
        if self.motion != ViewportMotion.LEFT2RIGHT:
            return
        if self.millisperpix == 0:
            return
        period: int = 1 if self.w == 0 else int(self.w)
        ox_new: int = (int(time_millis) // int(self.millisperpix)) % period
        if ox_new == self.ox:
            return
        self.ox = ox_new
        self.dirty = 1

    def draw(self) -> None:
        """Stub draw (no time_millis). Clears dirty at end of draw phase.

        Bbox skip opportunity: if this shape bbox and overlapping higher-Z
        bboxes are not dirty, skip redraw. Stub: always fall through.
        """
        self.dirty = 0

    def any_dirty(self) -> int:
        """Own dirty bit or recursive any on the ContentShape child."""
        if int(self.dirty):
            return 1
        return content_child_any_dirty(self.child_idx)

    def paint_local(self) -> None:
        """Paint 2a: child then window bake. Stay dirty. No glass."""
        if not int(self.any_dirty()):
            return
        content_child_paint_local(self.child_idx)
        self.local_bake_hits = int(getattr(self, "local_bake_hits", 0)) + 1

    def clear_dirty(self) -> None:
        content_child_clear_dirty(self.child_idx)
        self.dirty = 0


# Class defs load emitters to add update_c / draw_c (not defined above).
from .emitters_c import install_viewport  # noqa: E402

install_viewport(ViewportShape)
ContentShape.register(ViewportShape)
