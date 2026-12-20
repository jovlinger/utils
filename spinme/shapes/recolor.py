"""RecolorShape -- Iteration 1 Python IR (exact RGB remap, keep a2).

Name mangling (1:1):
  Python RecolorShape            <->  C RecolorShape_struct
                                        (twins ta_shape_recolor_t)
  Python RecolorShape.enum_value <->  C TA_SHAPE_TAG_RECOLOR = 6
  Python RecolorShape.update     <->  C RecolorShape_update
  Python RecolorShape.draw       <->  C RecolorShape_draw
  Python RecolorShape.update_c   <->  C emitter in emitters_c.py
  Python RecolorShape.draw_c     <->  C emitter in emitters_c.py
  Python RecolorShape.bake       <->  C ta_shape_recolor_bake (Python only)

Wraps a child (BitMap / L2R / Viewport / nested Recolor). Each child pixel
whose RGB equals (from_r6, from_g6, from_b6) is rewritten to
(to_r6, to_g6, to_b6) with the original a2 unchanged. TRANSPARENT holes and
non-matching RGB pass through. from_* / to_* are r6/g6/b6 masked to 6 bits.

Recolor does not advance from time_millis (from/to + child_idx are static
until an app rewrite). Dirty is cleared on update entry; draw clears dirty
at end of draw phase. Full bake twin remains C ta_shape_recolor_bake.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Mapping, Optional, Protocol, Sequence

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_RECOLOR,
)
from .pack66 import TA_PACK66_TRANSPARENT, pack66_rgba, unpack66
from .shape import (
    ContentShape,
    Shape,
    content_child_any_dirty,
    content_child_clear_dirty,
    content_child_paint_local,
    require_content_child,
    shape_table_get,
)


class _PixmapChild(Protocol):
    w: int
    h: int
    pixels: Optional[Sequence[int]]


@dataclass
class RecolorShape(ContentShape):
    """Python IR Recolor. C: RecolorShape_struct / ta_shape_recolor_t.

    pixels is the bake target (table-owned in C); not a PyObject on device.
    Slot identity is a 10-bit idx into TA_SHAPE_MAX / TA_SD_SLOTS.
    """

    enum_value: ClassVar[int] = TA_SHAPE_TAG_RECOLOR
    c_struct_name: ClassVar[str] = "RecolorShape_struct"
    c_update_name: ClassVar[str] = "RecolorShape_update"
    c_draw_name: ClassVar[str] = "RecolorShape_draw"
    c_dirty_name: ClassVar[str] = "RecolorShape_dirty"
    c_paint_local_name: ClassVar[str] = "RecolorShape_paint_local"
    c_paint_screen_name: ClassVar[str] = "RecolorShape_paint_screen"
    c_clear_dirty_name: ClassVar[str] = "RecolorShape_clear_dirty"

    tag: int = TA_SHAPE_TAG_RECOLOR
    dirty: int = 0
    w: int = 0
    h: int = 0
    pixels: Optional[List[int]] = field(default=None)
    child_idx: int = 0  # 10-bit idx; C unsigned child_idx
    from_r6: int = 0
    from_g6: int = 0
    from_b6: int = 0
    to_r6: int = 0
    to_g6: int = 0
    to_b6: int = 0

    def struct_c(self) -> str:
        """Emit RecolorShape_struct -- 1:1 with ta_shape_recolor_t."""
        return (
            "/* RecolorShape_struct -- 1:1 Python RecolorShape.\n"
            " * Twins ta_shape_recolor_t (host/shape/ta_shape_recolor.h).\n"
            f" * Table slot: 10-bit idx, TA_SHAPE_MAX={TA_SHAPE_MAX} "
            f"TA_SD_SLOTS={TA_SD_SLOTS}.\n"
            " */\n"
            "typedef struct RecolorShape_struct {\n"
            "    /* TA_SHAPE_TAG_RECOLOR = 6; Class.enum_value */\n"
            "    uint8_t tag;\n"
            "    uint8_t dirty;\n"
            "    uint16_t w;\n"
            "    uint16_t h;\n"
            "    /* bake target; table-owned */\n"
            "    ta_pack66_t *pixels;\n"
            "    /* 10-bit ContentShape idx; XY rejected */\n"
            "    unsigned child_idx;\n"
            "    uint8_t from_r6;\n"
            "    uint8_t from_g6;\n"
            "    uint8_t from_b6;\n"
            "    uint8_t to_r6;\n"
            "    uint8_t to_g6;\n"
            "    uint8_t to_b6;\n"
            "} RecolorShape_struct;\n"
        )

    def check_content_child(self, table: Mapping[int, object]) -> None:
        """Type-check child_idx. Raises TypeError if the child is XYShape."""
        ch: Optional[object] = table.get(int(self.child_idx))
        if isinstance(ch, Shape):
            require_content_child(ch, "Recolor")

    def set_content_child(self, child: ContentShape, idx: int) -> None:
        """Bind the ContentShape child. Raises TypeError on XYShape."""
        require_content_child(child, "Recolor")
        self.child_idx = int(idx)

    def bake(self, table: Mapping[int, _PixmapChild]) -> int:
        """1:1 ta_shape_recolor_bake. Sets w/h; fills pixels. 0 or -1."""
        if self.pixels is None:
            return -1
        child: Optional[_PixmapChild] = table.get(self.child_idx)
        if isinstance(child, Shape):
            require_content_child(child, "Recolor")
        if (
            child is None
            or child.pixels is None
            or int(child.w) == 0
            or int(child.h) == 0
        ):
            return -1
        n: int = int(child.w) * int(child.h)
        if len(child.pixels) < n or len(self.pixels) < n:
            return -1
        self.w = int(child.w)
        self.h = int(child.h)
        fr: int = int(self.from_r6) & 63
        fg: int = int(self.from_g6) & 63
        fb: int = int(self.from_b6) & 63
        tr: int = int(self.to_r6) & 63
        tg: int = int(self.to_g6) & 63
        tb: int = int(self.to_b6) & 63
        i: int
        for i in range(n):
            px: int = int(child.pixels[i])
            if px == TA_PACK66_TRANSPARENT:
                self.pixels[i] = TA_PACK66_TRANSPARENT
                continue
            r: int
            g: int
            b: int
            a: int
            r, g, b, a = unpack66(px)
            if r == fr and g == fg and b == fb:
                self.pixels[i] = pack66_rgba(tr, tg, tb, a)
            else:
                self.pixels[i] = px
        return 0

    def update(self, time_millis: int) -> None:
        """Static remap: clear dirty on entry; time does not mutate fields."""
        _ = time_millis
        self.dirty = 0

    def draw(self) -> None:
        """Stub draw. Clears dirty at end of draw phase."""
        self.dirty = 0

    def any_dirty(self) -> int:
        """Own dirty bit or recursive any on the ContentShape child."""
        if int(self.dirty):
            return 1
        return content_child_any_dirty(self.child_idx)

    def paint_local(self) -> None:
        """Paint 2a: child then remap bake if pixels exist. Stay dirty."""
        if not int(self.any_dirty()):
            return
        content_child_paint_local(self.child_idx)
        child = shape_table_get(self.child_idx)
        if (
            self.pixels is not None
            and child is not None
            and getattr(child, "pixels", None) is not None
        ):
            self.bake({int(self.child_idx): child})  # type: ignore[arg-type]
        self.local_bake_hits = int(getattr(self, "local_bake_hits", 0)) + 1

    def clear_dirty(self) -> None:
        content_child_clear_dirty(self.child_idx)
        self.dirty = 0


from .emitters_c import install_recolor  # noqa: E402

install_recolor(RecolorShape)
ContentShape.register(RecolorShape)
