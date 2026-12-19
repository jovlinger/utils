"""L2RShape -- Iteration 1 Python IR (left-to-right child row).

Name mangling (1:1):
  Python L2RShape            <->  C L2RShape_struct
                                    (twins ta_shape_l2r_t)
  Python L2RShape.enum_value <->  C TA_SHAPE_TAG_L2R = 2
  Python L2RShape.update     <->  C L2RShape_update
  Python L2RShape.draw       <->  C L2RShape_draw
  Python L2RShape.update_c   <->  C emitter in emitters_c.py
  Python L2RShape.draw_c     <->  C emitter in emitters_c.py

Shapepack (idx packing tags 11/10/01/00) twins ta_shapepack_encode /
ta_shapepack_decode_word in host/shape/ta_shape_l2r.c.

L2R rows do not advance from time_millis (child idxs + kernings are
static until an app rewrite of pack). Dirty is cleared on update entry;
draw clears dirty at end of draw phase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Mapping, Optional, Protocol, Sequence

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

# Word tag in top 2 bits: packing density. C: TA_PACK_TAG_* in ta_shape_l2r.h.
TA_PACK_TAG_3x10: int = 3  # 11: three 10-bit idxs
TA_PACK_TAG_4x7: int = 2  # 10: four 7-bit idxs
TA_PACK_TAG_5x6: int = 1  # 01: five 6-bit idxs
TA_PACK_TAG_6x5: int = 0  # 00: six 5-bit idxs
TA_SHAPEPACK_END: int = 0  # zero idx terminator in unpacked stream


class _SizedChild(Protocol):
    w: int
    h: int


def bits_per_idx(tag: int) -> int:
    """1:1 C bits_per_idx. -1 on unknown tag."""
    if tag == TA_PACK_TAG_3x10:
        return 10
    if tag == TA_PACK_TAG_4x7:
        return 7
    if tag == TA_PACK_TAG_5x6:
        return 6
    if tag == TA_PACK_TAG_6x5:
        return 5
    return -1


def idxs_per_word(tag: int) -> int:
    """1:1 C idxs_per_word. -1 on unknown tag."""
    if tag == TA_PACK_TAG_3x10:
        return 3
    if tag == TA_PACK_TAG_4x7:
        return 4
    if tag == TA_PACK_TAG_5x6:
        return 5
    if tag == TA_PACK_TAG_6x5:
        return 6
    return -1


def shapepack_encode(
    idxs: Sequence[int], tag: int, out_cap: int
) -> Optional[List[int]]:
    """1:1 ta_shapepack_encode. Packed words including terminator, or None."""
    bpi: int = bits_per_idx(tag)
    ipw: int = idxs_per_word(tag)
    if bpi < 0 or out_cap < 0:
        return None
    n: int = len(idxs)
    out: List[int] = []
    i: int = 0
    while i < n:
        if len(out) >= out_cap:
            return None
        word: int = (tag & 3) << 30
        slot: int
        for slot in range(ipw):
            if i >= n:
                break
            mask: int = (1 << bpi) - 1
            if idxs[i] > mask:
                return None
            word |= (int(idxs[i]) & mask) << (slot * bpi)
            i += 1
        out.append(word & 0xFFFFFFFF)
    if len(out) >= out_cap:
        return None
    out.append(((tag & 3) << 30) & 0xFFFFFFFF)
    return out


def shapepack_decode_word(word: int, max_n: int = 8) -> List[int]:
    """1:1 ta_shapepack_decode_word. Empty list means terminator / empty."""
    tag: int = (int(word) >> 30) & 3
    bpi: int = bits_per_idx(tag)
    ipw: int = idxs_per_word(tag)
    if bpi < 0 or max_n <= 0:
        return []
    idxs: List[int] = []
    any_nz: bool = False
    slot: int
    for slot in range(ipw):
        if len(idxs) >= max_n:
            break
        mask: int = (1 << bpi) - 1
        v: int = (int(word) >> (slot * bpi)) & mask
        if v != 0:
            any_nz = True
        idxs.append(v)
    if not any_nz:
        return []
    return idxs


@dataclass
class L2RShape(ContentShape):
    """Python IR left-to-right row. C: L2RShape_struct / ta_shape_l2r_t.

    pack is zero-terminated shapepack words; kernings is signed int8 per
    unpacked item. Slot identity is a 10-bit idx into TA_SHAPE_MAX /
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
            wi += 1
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
