"""L2RShape -- Iteration 1 Python IR (left-to-right child row).

Name mangling (1:1):
  Python L2RShape            <->  C L2RShape_struct
                                    (twins ta_shape_l2r_t)
  Python L2RShape.enum_value <->  C TA_SHAPE_TAG_L2R = 2
  Python L2RShape.update     <->  C L2RShape_update
  Python L2RShape.draw       <->  C L2RShape_draw
  Python L2RShape.update_c   <->  C emitter in emitters_c.py
  Python L2RShape.draw_c     <->  C emitter in emitters_c.py

Shapepack (index packing tags 11/10/01/00) lives in shapepack.py and
twins ta_shapepack_encode / ta_shapepack_word_ends in
host/shape/ta_shape_l2r.c. Child indexes are read from the packed words
with shapepack_get and shapepack_foldl; the list stays packed.
The list ends in the word whose last index is 0.

L2R rows do not advance from time_millis (child idxs + kernings are
static until an app rewrite of pack). Dirty is cleared on update entry;
draw clears dirty at end of draw phase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Mapping, Optional, Protocol

from .shape import (
    register_shape_class,
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_L2R,
)
from .shape import (
    ContentShape,
    Shape,
    child_any_dirty,
    require_content_child,
    shared_struct,
)
from .shapepack import (  # noqa: F401  re-export for existing imports
    TA_PACK_TAG_3x10,
    TA_PACK_TAG_4x7,
    TA_PACK_TAG_5x6,
    TA_PACK_TAG_6x5,
    TA_SHAPEPACK_END,
    bits_per_idx,
    idxs_per_word,
    shapepack_decode_word,
    shapepack_encode,
    shapepack_foldl,
    shapepack_get,
    shapepack_word_ends,
    shapepack_word_slots,
)


class _SizedChild(Protocol):
    w: int
    h: int


@dataclass
@shared_struct()
class L2RShape(ContentShape):
    """Python IR left-to-right row. C: L2RShape_struct / ta_shape_l2r_t.

    pack is a shapepack: bit-packed words of child shape indexes. The
    list ends in the word whose last index is 0. kernings is signed int8
    per unpacked item. Slot identity is a 10-bit idx into TA_SHAPE_MAX /
    TA_SD_SLOTS, not a PyObject.
    """

    enum_value: ClassVar[int] = TA_SHAPE_TAG_L2R
    c_struct_name: ClassVar[str] = "L2RShape_struct"
    c_update_name: ClassVar[str] = "L2RShape_update"
    c_draw_name: ClassVar[str] = "L2RShape_draw"
    c_dirty_name: ClassVar[str] = "L2RShape_dirty"
    c_paint_local_name: ClassVar[str] = "L2RShape_paint_local"
    c_paint_screen_name: ClassVar[str] = "L2RShape_paint_screen"
    c_clear_dirty_name: ClassVar[str] = "L2RShape_clear_dirty"

    # Fields come from L2RShape_struct in lib/ta_shape_dispatch.h.


    def check_content_children(self, table: Mapping[int, object]) -> None:
        """Type-check packed idxs. Raises TypeError if any child is XYShape."""
        pos: int = 0
        while True:
            idx: int = shapepack_get(self.pack, pos)
            if idx == 0:
                break
            ch: Optional[object] = table.get(idx)
            if isinstance(ch, Shape):
                require_content_child(ch, "L2R")
            pos += 1

    def compute_size(self, table: Mapping[int, _SizedChild]) -> int:
        """1:1 ta_shape_l2r_compute_size. Sets self.w / self.h. 0 or -1.

        Shape children must be ContentShape (XYShape is a hard TypeError).
        Protocol-only size stubs (w/h) remain legal for packing tests.
        """
        if self.pack is None:
            return -1
        wsum: int = 0
        hmax: int = 0
        item: int = 0
        ended: int = 0
        wi: int
        for wi in range(len(self.pack)):
            v: int
            for v in shapepack_word_slots(self.pack[wi]):
                if v == TA_SHAPEPACK_END:
                    continue
                ch: Optional[_SizedChild] = table.get(v)
                if ch is None:
                    return -1
                if isinstance(ch, Shape):
                    require_content_child(ch, "L2R")
                wsum += int(ch.w)
                if int(ch.h) > hmax:
                    hmax = int(ch.h)
                kern: int = 0
                if self.kernings is not None and item < self.n_items:
                    kern = int(self.kernings[item])
                wsum += kern
                item += 1
            if shapepack_word_ends(self.pack[wi]):
                ended = 1
                break
        if not ended:
            return -1
        self.w = 0 if wsum < 0 else wsum
        self.h = hmax
        return 0

    def update(self, time_millis: int) -> None:
        """Static row: clear dirty on entry; time does not mutate fields."""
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
        """Paint 2a: recurse packed children, bake row, stay dirty."""
        if not int(self.any_dirty()):
            return
        def paint_child(acc: int, child: Optional[Shape]) -> int:
            if isinstance(child, ContentShape):
                child.paint_local()
            return acc

        shapepack_foldl(self.pack, paint_child, 0)
        self.local_bake_hits = int(getattr(self, "local_bake_hits", 0)) + 1

    def clear_dirty(self) -> None:
        """Clear packed children, then this row's dirty bit."""
        def clear_child(acc: int, child: Optional[Shape]) -> int:
            if isinstance(child, ContentShape):
                child.clear_dirty()
            return acc

        shapepack_foldl(self.pack, clear_child, 0)
        self.dirty = 0


from .emitters_c import install_l2r  # noqa: E402

install_l2r(L2RShape)
register_shape_class(L2RShape)
