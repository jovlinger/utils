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
twins ta_shapepack_encode / ta_shapepack_decode_word /
ta_shapepack_unpack in host/shape/ta_shape_l2r.c.
The list ends in the word whose last index is 0.

L2R rows do not advance from time_millis (child idxs + kernings are
static until an app rewrite of pack). Dirty is cleared on update entry;
draw clears dirty at end of draw phase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Mapping, Optional, Protocol

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_L2R,
)
from .shape import (
    ContentShape,
    Shape,
    content_child_any_dirty,
    content_child_clear_dirty,
    content_child_paint_local,
    require_content_child,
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
    shapepack_unpack,
    shapepack_word_ends,
    shapepack_word_slots,
)


class _SizedChild(Protocol):
    w: int
    h: int


@dataclass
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

    tag: int = TA_SHAPE_TAG_L2R
    dirty: int = 0
    w: int = 0
    h: int = 0
    pixels: Optional[List[int]] = field(default=None)
    pack: Optional[List[int]] = field(default=None)
    kernings: Optional[List[int]] = field(default=None)
    n_items: int = 0

    def struct_c(self) -> str:
        """Emit L2RShape_struct -- 1:1 with ta_shape_l2r_t."""
        return (
            "/* L2RShape_struct -- 1:1 Python L2RShape.\n"
            " * Twins ta_shape_l2r_t (host/shape/ta_shape_l2r.h).\n"
            f" * Table slot: 10-bit idx, TA_SHAPE_MAX={TA_SHAPE_MAX} "
            f"TA_SD_SLOTS={TA_SD_SLOTS}.\n"
            " */\n"
            "typedef struct L2RShape_struct {\n"
            "    /* TA_SHAPE_TAG_L2R = 2; Class.enum_value */\n"
            "    uint8_t tag;\n"
            "    uint8_t dirty;\n"
            "    uint16_t w;\n"
            "    uint16_t h;\n"
            "    /* optional bake; may be NULL */\n"
            "    ta_pack66_t *pixels;\n"
            "    /* ContentShape idxs; XY rejected */\n"
            "    const uint32_t *pack;\n"
            "    /* signed int8 per unpacked item */\n"
            "    const int8_t *kernings;\n"
            "    /* unpacked count (excl terminator) */\n"
            "    size_t n_items;\n"
            "} L2RShape_struct;\n"
        )

    def packed_idxs(self) -> List[int]:
        """Child shape indexes from pack, via shapepack_unpack.

        C twin: ta_shapepack_unpack. Stops at the word whose last index is 0.
        """
        return shapepack_unpack(self.pack)

    def check_content_children(self, table: Mapping[int, object]) -> None:
        """Type-check packed idxs. Raises TypeError if any child is XYShape."""
        idx: int
        for idx in self.packed_idxs():
            ch: Optional[object] = table.get(idx)
            if ch is None:
                continue
            if isinstance(ch, Shape):
                require_content_child(ch, "L2R")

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
        idx: int
        for idx in self.packed_idxs():
            if content_child_any_dirty(idx):
                return 1
        return 0

    def paint_local(self) -> None:
        """Paint 2a: recurse packed children, bake row, stay dirty."""
        if not int(self.any_dirty()):
            return
        idx: int
        for idx in self.packed_idxs():
            content_child_paint_local(idx)
        self.local_bake_hits = int(getattr(self, "local_bake_hits", 0)) + 1

    def clear_dirty(self) -> None:
        """Clear packed children, then this row's dirty bit."""
        idx: int
        for idx in self.packed_idxs():
            content_child_clear_dirty(idx)
        self.dirty = 0


from .emitters_c import install_l2r  # noqa: E402

install_l2r(L2RShape)
ContentShape.register(L2RShape)
