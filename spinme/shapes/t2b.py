"""T2BShape -- Iteration 1 Python IR (top-to-bottom child stack, H justify).

Name mangling (1:1):
  Python T2BShape            <->  C T2BShape_struct
                                   (twins ta_shape_t2b_t)
  Python T2BShape.enum_value <->  C TA_SHAPE_TAG_T2B = 5
  Python T2BShape.update     <->  C T2BShape_update
  Python T2BShape.draw       <->  C T2BShape_draw
  Python T2BShape.update_c   <->  C emitter in emitters_c.py
  Python T2BShape.draw_c     <->  C emitter in emitters_c.py
  Python t2b_isqrt           <->  C ta_t2b_isqrt (Python only)
  Python T2BShape.child_ox   <->  C ta_t2b_child_ox (Python only)
  Python T2BShape.compute_size <-> C ta_shape_t2b_compute_size (Python only)

Shapepack of BitMap/L2R child idxs plus signed vertical kernings. Optional
circle-edge ox for LEFT/RIGHT justify (CENTER ignores radius). T2B does
not advance from time_millis (pack + kernings are static until an app
rewrite). Dirty is cleared on update entry; draw clears dirty at end of
draw phase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Mapping, Optional, Protocol

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_BITMAP,
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_T2B,
)
from .l2r import TA_SHAPEPACK_END, shapepack_decode_word
from .shape import (
    ContentShape,
    Shape,
    content_child_any_dirty,
    content_child_clear_dirty,
    content_child_paint_local,
    require_content_child,
)

# Horizontal placement of each child within the T2B exterior.
# C: TA_T2B_JUSTIFY_* in ta_shape_t2b.h.
TA_T2B_JUSTIFY_LEFT: int = 0
TA_T2B_JUSTIFY_CENTER: int = 1
TA_T2B_JUSTIFY_RIGHT: int = 2


class _TaggedSizedChild(Protocol):
    tag: int
    w: int
    h: int


def t2b_isqrt(n: int) -> int:
    """1:1 ta_t2b_isqrt. Integer sqrt, no libm."""
    nn: int = int(n) & 0xFFFFFFFF
    if nn <= 1:
        return nn
    x: int = nn
    y: int = (x + 1) // 2
    while y < x:
        x = y
        y = (x + nn // x) // 2
    return x


@dataclass
class T2BShape(ContentShape):
    """Python IR top-to-bottom stack. C: T2BShape_struct / ta_shape_t2b_t.

    pack is zero-terminated shapepack words; kernings is signed int8 per
    unpacked item. Slot identity is a 10-bit idx into TA_SHAPE_MAX /
    TA_SD_SLOTS, not a PyObject.
    """

    enum_value: ClassVar[int] = TA_SHAPE_TAG_T2B
    c_struct_name: ClassVar[str] = "T2BShape_struct"
    c_update_name: ClassVar[str] = "T2BShape_update"
    c_draw_name: ClassVar[str] = "T2BShape_draw"
    c_dirty_name: ClassVar[str] = "T2BShape_dirty"
    c_paint_local_name: ClassVar[str] = "T2BShape_paint_local"
    c_paint_screen_name: ClassVar[str] = "T2BShape_paint_screen"
    c_clear_dirty_name: ClassVar[str] = "T2BShape_clear_dirty"

    tag: int = TA_SHAPE_TAG_T2B
    dirty: int = 0
    w: int = 0
    h: int = 0
    pixels: Optional[List[int]] = field(default=None)
    pack: Optional[List[int]] = field(default=None)
    kernings: Optional[List[int]] = field(default=None)
    n_items: int = 0
    justify: int = TA_T2B_JUSTIFY_LEFT
    radius: int = 0
    circle_cx: int = 0
    circle_cy: int = 0

    def struct_c(self) -> str:
        """Emit T2BShape_struct -- 1:1 with ta_shape_t2b_t."""
        return (
            "/* T2BShape_struct -- 1:1 Python T2BShape.\n"
            " * Twins ta_shape_t2b_t (host/shape/ta_shape_t2b.h).\n"
            f" * Table slot: 10-bit idx, TA_SHAPE_MAX={TA_SHAPE_MAX} "
            f"TA_SD_SLOTS={TA_SD_SLOTS}.\n"
            " */\n"
            "typedef struct T2BShape_struct {\n"
            "    /* TA_SHAPE_TAG_T2B = 5; Class.enum_value */\n"
            "    uint8_t tag;\n"
            "    uint8_t dirty;\n"
            "    uint16_t w;\n"
            "    uint16_t h;\n"
            "    /* bake target; may be NULL */\n"
            "    ta_pack66_t *pixels;\n"
            "    /* ContentShape idxs; XY rejected */\n"
            "    const uint32_t *pack;\n"
            "    /* signed vertical gap after item */\n"
            "    const int8_t *kernings;\n"
            "    size_t n_items;\n"
            "    /* TA_T2B_JUSTIFY_* */\n"
            "    uint8_t justify;\n"
            "    /* 0 = off; circle-edge LEFT/RIGHT */\n"
            "    uint16_t radius;\n"
            "    int16_t circle_cx;\n"
            "    int16_t circle_cy;\n"
            "} T2BShape_struct;\n"
        )

    def packed_idxs(self) -> List[int]:
        """Unpacked child idxs from pack (excludes terminator zeros)."""
        out: List[int] = []
        if self.pack is None:
            return out
        wi: int
        for wi in range(len(self.pack)):
            got: List[int] = shapepack_decode_word(self.pack[wi], 8)
            if len(got) == 0:
                break
            v: int
            for v in got:
                if v != TA_SHAPEPACK_END:
                    out.append(v)
        return out

    def check_content_children(self, table: Mapping[int, object]) -> None:
        """Type-check packed idxs. Raises TypeError if any child is XYShape."""
        idx: int
        for idx in self.packed_idxs():
            ch: Optional[object] = table.get(idx)
            if isinstance(ch, Shape):
                require_content_child(ch, "T2B")

    def child_ox(self, ex: int, abs_y: int, child_w: int) -> int:
        """1:1 ta_t2b_child_ox. Child origin x relative to exterior at (ex,ey)."""
        if child_w < 0:
            return 0
        if self.justify == TA_T2B_JUSTIFY_CENTER:
            return (int(self.w) - child_w) // 2
        if self.radius == 0:
            if self.justify == TA_T2B_JUSTIFY_RIGHT:
                return int(self.w) - child_w
            return 0
        dy: int = abs_y - int(self.circle_cy)
        if dy < 0:
            dy = -dy
        half: int
        if dy >= int(self.radius):
            half = 0
        else:
            r2: int = int(self.radius) * int(self.radius)
            d2: int = dy * dy
            half = t2b_isqrt(r2 - d2)
        if self.justify == TA_T2B_JUSTIFY_RIGHT:
            edge: int = int(self.circle_cx) + half
            return edge - child_w - ex
        edge = int(self.circle_cx) - half
        return edge - ex

    def compute_size(self, table: Mapping[int, _TaggedSizedChild]) -> int:
        """1:1 ta_shape_t2b_compute_size. Sets self.w / self.h. 0 or -1."""
        if self.pack is None:
            return -1
        wmax: int = 0
        hsum: int = 0
        item: int = 0
        wi: int = 0
        while True:
            if wi >= len(self.pack):
                return -1
            got: List[int] = shapepack_decode_word(self.pack[wi], 8)
            if len(got) == 0:
                break
            v: int
            for v in got:
                if v == TA_SHAPEPACK_END:
                    continue
                ch: Optional[_TaggedSizedChild] = table.get(v)
                if ch is None:
                    return -1
                if isinstance(ch, Shape):
                    require_content_child(ch, "T2B")
                if ch.tag == TA_SHAPE_TAG_L2R or ch.tag == TA_SHAPE_TAG_BITMAP:
                    cw: int = int(ch.w)
                    chh: int = int(ch.h)
                else:
                    return -1
                if cw > wmax:
                    wmax = cw
                hsum += chh
                kern: int = 0
                if self.kernings is not None and item < self.n_items:
                    kern = int(self.kernings[item])
                hsum += kern
                item += 1
            wi += 1
        self.w = 0 if wmax < 0 else wmax
        self.h = 0 if hsum < 0 else hsum
        return 0

    def update(self, time_millis: int) -> None:
        """Static stack: clear dirty on entry; time does not mutate fields."""
        _ = time_millis
        self.dirty = 0

    def draw(self) -> None:
        """Stub draw. Clears dirty at end of draw phase."""
        self.dirty = 0

    def any_dirty(self) -> int:
        """Own dirty bit or recursive any on packed ContentShape children."""
        if int(self.dirty):
            return 1
        idx: int
        for idx in self.packed_idxs():
            if content_child_any_dirty(idx):
                return 1
        return 0

    def paint_local(self) -> None:
        """Paint 2a: recurse packed children, bake stack, stay dirty."""
        if not int(self.any_dirty()):
            return
        idx: int
        for idx in self.packed_idxs():
            content_child_paint_local(idx)
        self.local_bake_hits = int(getattr(self, "local_bake_hits", 0)) + 1

    def clear_dirty(self) -> None:
        idx: int
        for idx in self.packed_idxs():
            content_child_clear_dirty(idx)
        self.dirty = 0


from .emitters_c import install_t2b  # noqa: E402

install_t2b(T2BShape)
ContentShape.register(T2BShape)
