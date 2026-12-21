"""Shapepack -- bit-packed lists of shape indexes, Python side of the C twin.

C twin: ta_shapepack_encode / ta_shapepack_word_ends in
host/shape/ta_shape_l2r.c, and shapepack_foldl, shapepack_get, and
shapepack_set in shapes/lib/ta_shape_dispatch.c.
Packed lists stay packed. Indexed reads use shapepack_get, indexed
writes use shapepack_set, and iteration uses shapepack_foldl.

A shapepack is an array of uint32_t words. Each word stores several
10-bit shape-table indexes. The top 2 bits of the word choose how many
indexes the word holds and how wide each index is:

  top bits 11 (tag 3): three indexes, 10 bits each
  top bits 10 (tag 2): four indexes, 7 bits each
  top bits 01 (tag 1): five indexes, 6 bits each
  top bits 00 (tag 0): six indexes, 5 bits each

Indexes sit in the low 30 bits, first index in the lowest bits.

End of the list: look only at the last index stored in the word.
If that last index is 0, the list ends in this word. Earlier indexes in
the same word do not decide the end. A zero in an earlier position is
padding or an unused index, and it is skipped. A word whose indexes are
all zero is the usual terminator, because its last index is 0.

A final word that is only partly filled has zero padding in its unused
last positions, so its last index is 0 and that word ends the list.
A word that fills every position with a nonzero index does not end the
list; the next word continues it. The encoder still appends a terminator
word whose indexes are all zero, which ends a list whose last data word
is full.

L2RShape.pack and T2BShape.pack are shapepacks of child shape indexes.
The list of XYShape roots used by paint 2b is also a shapepack, held by
a static root (see mem.py).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Iterator, List, Optional, Sequence

if TYPE_CHECKING:
    from .shape import Shape

# Word tag in top 2 bits: packing density. C: TA_PACK_TAG_* in ta_shape_l2r.h.
TA_PACK_TAG_3x10: int = 3  # 11: three 10-bit idxs
TA_PACK_TAG_4x7: int = 2  # 10: four 7-bit idxs
TA_PACK_TAG_5x6: int = 1  # 01: five 6-bit idxs
TA_PACK_TAG_6x5: int = 0  # 00: six 5-bit idxs
TA_SHAPEPACK_END: int = 0  # zero index; ends the list when it is the last item


def bits_per_idx(tag: int) -> int:
    """1:1 C bits_per_idx. Width in bits of one index for this word tag."""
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
    """1:1 C idxs_per_word. Number of indexes stored in one word."""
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
    # Terminator word: every index is zero, so its last index is zero.
    out.append(((tag & 3) << 30) & 0xFFFFFFFF)
    return out


def shapepack_decode_word(word: int, max_n: int = 8) -> List[int]:
    """Read the indexes stored in one packed word, including zero padding.

    The C product code reads one position at a time with
    ta_get_shapepack_word_index and does not build an index array.

    Returns every index stored in the word, including zero padding.
    Returns [] when every index in the word is zero (the terminator word).
    List iteration uses shapepack_word_ends, which looks only at the last
    index, so a partly filled word whose last index is zero also ends.
    """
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


def shapepack_word_slots(word: int) -> List[int]:
    """Every index stored in one word, in order, including zeros.

    C twin: ta_count_shapepack_word_slots and ta_get_shapepack_word_index.
    """
    tag: int = (int(word) >> 30) & 3
    bpi: int = bits_per_idx(tag)
    ipw: int = idxs_per_word(tag)
    if bpi < 0:
        return []
    mask: int = (1 << bpi) - 1
    slots: List[int] = []
    slot: int
    for slot in range(ipw):
        slots.append((int(word) >> (slot * bpi)) & mask)
    return slots


def shapepack_word_ends(word: int) -> int:
    """1:1 ta_shapepack_word_ends. 1 if this word ends the shape list.

    Only the last index in the word counts. If that index is 0, the list
    ends here. Zeros in earlier positions do not end the list.
    """
    slots: List[int] = shapepack_word_slots(word)
    if not slots:
        return 1
    if slots[-1] == TA_SHAPEPACK_END:
        return 1
    return 0


def _packed_indexes(pack: Optional[Sequence[int]]) -> Iterator[int]:
    """Yield nonzero indexes from packed words without storing an unpacked list."""
    if pack is None:
        return
    wi: int
    for wi in range(len(pack)):
        word: int = int(pack[wi])
        tag: int = (word >> 30) & 3
        bpi: int = bits_per_idx(tag)
        ipw: int = idxs_per_word(tag)
        mask: int = (1 << bpi) - 1
        slot: int
        for slot in range(ipw):
            v: int = (word >> (slot * bpi)) & mask
            if v != TA_SHAPEPACK_END:
                yield v
        if shapepack_word_ends(word):
            break


def shapepack_get(pack: Optional[Sequence[int]], i: int) -> int:
    """Return the shape index at position i of a packed shape list.

    Position i counts nonzero indexes from 0. Returns 0 if i is past the end.
    The lookup walks the packed words from the start, so it is O(n).
    C twin: shapepack_get.
    """
    seen: int = 0
    v: int
    for v in _packed_indexes(pack):
        if seen == int(i):
            return v
        seen += 1
    return 0


def shapepack_foldl(
    pack: Optional[Sequence[int]],
    fun: Callable[[Any, Optional["Shape"]], Any],
    acc: Any,
) -> Any:
    """Fold left over the shapes named by a packed shape list.

    The list stays packed. fun(acc, shape) returns the next accumulator.
    C twin: shapepack_foldl.
    """
    from .shape import shape_table_get

    v: int
    for v in _packed_indexes(pack):
        acc = fun(acc, shape_table_get(v))
    return acc


def shapepack_set(pack: List[int], i: int, idx: int) -> int:
    """Replace the shape index at position i of a packed shape list.

    If idx fits the bit width of the word that contains position i, only
    those bits change. Otherwise the whole list is rewritten with 10-bit
    indexes. One actor owns the list during the rewrite.
    Returns 0 on success and -1 if the position or index is invalid.
    C twin: shapepack_set.
    """
    if idx <= 0 or idx > 0x3FF or i < 0:
        return -1
    seen: int = 0
    wi: int
    for wi in range(len(pack)):
        word: int = int(pack[wi])
        tag: int = (word >> 30) & 3
        bpi: int = bits_per_idx(tag)
        ipw: int = idxs_per_word(tag)
        mask: int = (1 << bpi) - 1
        slot: int
        for slot in range(ipw):
            cur: int = (word >> (slot * bpi)) & mask
            if cur == 0:
                continue
            if seen == i:
                if idx <= mask:
                    word &= ~(mask << (slot * bpi))
                    word |= (idx & mask) << (slot * bpi)
                    pack[wi] = word
                    return 0
                count: int = 0
                while shapepack_get(pack, count) != 0:
                    count += 1
                rewritten = []
                word_out: int = TA_PACK_TAG_3x10 << 30
                filled: int = 0
                k: int
                for k in range(count):
                    value: int = idx if k == i else shapepack_get(pack, k)
                    word_out |= (value & 0x3FF) << (filled * 10)
                    filled += 1
                    if filled == 3:
                        rewritten.append(word_out)
                        word_out = TA_PACK_TAG_3x10 << 30
                        filled = 0
                if filled:
                    rewritten.append(word_out)
                rewritten.append(TA_PACK_TAG_3x10 << 30)
                if rewritten is None:
                    return -1
                pack[:] = rewritten
                return 0
            seen += 1
        if shapepack_word_ends(word):
            break
    return -1
