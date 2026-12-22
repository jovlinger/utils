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

from .shape import (
    register_shape_class,
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_BITMAP,
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_T2B,
)
from .shapepack import (
    TA_SHAPEPACK_END,
    shapepack_foldl,
    shapepack_get,
    shapepack_word_ends,
    shapepack_word_slots,
)
from .shape import (
    ContentShape,
    Shape,
    child_any_dirty,
    require_content_child,
    shared_struct,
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
@shared_struct(defaults={"justify": TA_T2B_JUSTIFY_LEFT})
class T2BShape(ContentShape):
    """Python IR top-to-bottom stack. C: T2BShape_struct / ta_shape_t2b_t.

    pack is a shapepack of child shape indexes, ending in the word whose
    last index is 0; kernings is signed int8 per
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

    # Fields come from T2BShape_struct in lib/ta_shape_dispatch.h.


    def check_content_children(self, table: Mapping[int, object]) -> None:
        """Type-check packed idxs. Raises TypeError if any child is XYShape."""
        pos: int = 0
        while True:
            idx: int = shapepack_get(self.pack, pos)
            if idx == 0:
                break
            ch: Optional[object] = table.get(idx)
            if isinstance(ch, Shape):
                require_content_child(ch, "T2B")
            pos += 1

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
        ended: int = 0
        wi: int
        for wi in range(len(self.pack)):
            v: int
            for v in shapepack_word_slots(self.pack[wi]):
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
            if shapepack_word_ends(self.pack[wi]):
                ended = 1
                break
        if not ended:
            return -1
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
        def visit(acc: int, child: Optional[Shape]) -> int:
            if acc:
                return 1
            return child_any_dirty(child)

        return int(shapepack_foldl(self.pack, visit, 0))

    def paint_local(self) -> None:
        """Paint 2a: recurse packed children, bake stack, stay dirty."""
        if not int(self.any_dirty()):
            return
        def paint_child(acc: int, child: Optional[Shape]) -> int:
            if isinstance(child, ContentShape):
                child.paint_local()
            return acc

        shapepack_foldl(self.pack, paint_child, 0)
        self.local_bake_hits = int(getattr(self, "local_bake_hits", 0)) + 1

    def clear_dirty(self) -> None:
        def clear_child(acc: int, child: Optional[Shape]) -> int:
            if isinstance(child, ContentShape):
                child.clear_dirty()
            return acc

        shapepack_foldl(self.pack, clear_child, 0)
        self.dirty = 0


from .emitters_c import install_t2b  # noqa: E402

install_t2b(T2BShape)
register_shape_class(T2BShape)
