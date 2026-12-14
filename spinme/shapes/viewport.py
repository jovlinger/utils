"""ViewportShape -- Iteration 1 Python IR exemplar.

Name mangling (1:1):
  Python ViewportShape            <->  C ViewportShape_struct
                                       (prefix twins ta_shape_viewport_t)
  Python ViewportShape.enum_value <->  C TA_SHAPE_TAG_VIEWPORT = 3
                                       (switch case / tag)
  Python ViewportShape.update_c   <->  C ViewportShape_update
  Python ViewportShape.draw_c     <->  C ViewportShape_draw (stub)

Product title scroll today lives on ta_ws_update_ctx (now_ms / scroll_ms /
scroll_step_px) and writes ta_shape_viewport_t.ox:
    ox = ((now_ms / scroll_ms) * step) % (content_w + TA_PHASE1_SCROLL_GAP)
IR illustration (Body): motion=LEFT2RIGHT, millisperpix=140 -- those fields
are on ViewportShape_struct so the emitted procedure can cast and read them.
millisperpix maps to product scroll_ms/step (ms per 1px of ox). Product
defaults are 40/2 = 20; the Body fixture uses 140.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Optional

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_VIEWPORT,
)
from .shape import Shape


class ViewportMotion:
    """Scroll axis baked into ViewportShape.update_c.

    C enum ViewportMotion. Product TITLE is LEFT2RIGHT (ox increases),
    matching TA_WS_UPD_TITLE_SCROLL over a title L2R child. TOP2BOTTOM
    would be oy; not used by product title.
    """

    NONE: int = 0
    LEFT2RIGHT: int = 1


@dataclass
class ViewportShape(Shape):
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
            "    uint8_t tag;           /* TA_SHAPE_TAG_VIEWPORT = 3; "
            "Class.enum_value */\n"
            "    uint8_t dirty;\n"
            "    uint16_t w;            /* window width */\n"
            "    uint16_t h;\n"
            "    ta_pack66_t *pixels;   /* window bake target; table-owned */\n"
            "    unsigned child_idx;    /* 10-bit idx; TA_SD_REF_BITS */\n"
            "    int16_t ox;\n"
            "    int16_t oy;\n"
            "    uint8_t motion;        /* IR; LEFT2RIGHT = product title ox */\n"
            "    uint32_t millisperpix; /* IR; product analog "
            "scroll_ms/scroll_step_px */\n"
            "} ViewportShape_struct;\n"
        )

    def update_c(self) -> str:
        """Emit the whole ViewportShape_update C procedure (not a template).

        Signature: timemillis + generic shape pointer. Casts to
        ViewportShape_struct *, reads motion/millisperpix (and w/ox/dirty),
        mutates ox, returns bool (true = dirty / did-update).
        """
        motion_name = (
            "LEFT2RIGHT" if self.motion == ViewportMotion.LEFT2RIGHT else str(self.motion)
        )
        return (
            "/* ViewportShape_update -- 1:1 with Python ViewportShape.update_c.\n"
            " * Zero Python runtime. shape is a pointer into the static 10-bit\n"
            f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
            f" * This instance: motion={motion_name} millisperpix={self.millisperpix}.\n"
            " * Product analog (ta_ws_ui.c update_title_scroll):\n"
            " *   ox = ((now_ms / scroll_ms) * step) % (content_w + GAP)\n"
            " * millisperpix stands in for scroll_ms/step (ms per 1px).\n"
            " * Window w stands in for period until content_w lives on the struct.\n"
            " */\n"
            "#define ViewportShape_enum_value 3  "
            "/* TA_SHAPE_TAG_VIEWPORT; Class.enum_value */\n"
            "enum {\n"
            "    VIEWPORT_MOTION_NONE = 0,\n"
            "    VIEWPORT_MOTION_LEFT2RIGHT = 1\n"
            "};\n"
            "\n"
            "bool ViewportShape_update(uint32_t timemillis, void *shape)\n"
            "{\n"
            "    ViewportShape_struct *vp;\n"
            "    uint32_t millisperpix;\n"
            "    uint32_t period;\n"
            "    int16_t ox_new;\n"
            "\n"
            "    vp = (ViewportShape_struct *)shape;\n"
            "    if (vp == NULL || vp->tag != ViewportShape_enum_value) {\n"
            "        return false;\n"
            "    }\n"
            "    /* Field read: motion. This instance motion="
            f"{motion_name}. */\n"
            "    if (vp->motion != VIEWPORT_MOTION_LEFT2RIGHT) {\n"
            "        return false;\n"
            "    }\n"
            "    /* Field read: millisperpix. This instance millisperpix="
            f"{self.millisperpix}. */\n"
            "    millisperpix = vp->millisperpix;\n"
            "    if (millisperpix == 0u) {\n"
            "        return false;\n"
            "    }\n"
            "    /* Field read: w (window). Product period is content_w + GAP. */\n"
            "    period = (vp->w == 0u) ? 1u : (uint32_t)vp->w;\n"
            "    ox_new = (int16_t)((timemillis / millisperpix) % period);\n"
            "    if (ox_new == vp->ox) {\n"
            "        return false; /* same now => quiet, like did_title=0 */\n"
            "    }\n"
            "    vp->ox = ox_new;\n"
            "    vp->dirty = 1;\n"
            "    return true;\n"
            "}\n"
        )

    def draw_c(self) -> str:
        """Stub draw emitter; bake twin remains C ta_viewport_bake."""
        return (
            "/* ViewportShape_draw -- 1:1 with Python ViewportShape.draw_c (stub).\n"
            " * Full draw/bake is ta_viewport_bake in the C hand twin.\n"
            " */\n"
            "bool ViewportShape_draw(void *shape)\n"
            "{\n"
            "    ViewportShape_struct *vp;\n"
            "\n"
            "    vp = (ViewportShape_struct *)shape;\n"
            "    if (vp == NULL || vp->tag != ViewportShape_enum_value) {\n"
            "        return false;\n"
            "    }\n"
            "    (void)vp;\n"
            "    return false;\n"
            "}\n"
        )
