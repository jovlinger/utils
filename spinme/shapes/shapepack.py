"""Shapepack -- bit-packed lists of shape indexes, Python side of the C twin.

C twin: ta_shapepack_encode / ta_shapepack_decode_word /
ta_shapepack_word_ends / ta_shapepack_unpack in
host/shape/ta_shape_l2r.c, and the generated pack walks in
shapes/generated/dispatch.gen.c.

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

from typing import List, Optional, Sequence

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
    """1:1 ta_shapepack_decode_word.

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

    C twin: the slot loop inside ta_shapepack_unpack.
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


def shapepack_unpack(pack: Optional[Sequence[int]]) -> List[int]:
    """1:1 ta_shapepack_unpack. Shape indexes from a bit-packed word array.

    Walks words from the start. In each word, yields each nonzero index.
    Stops after the word whose last index is 0, including that word's
    earlier nonzero indexes. Stops at the end of the array if no word
    has a zero last index.
    """
    out: List[int] = []
    if pack is None:
        return out
    wi: int
    for wi in range(len(pack)):
        slots: List[int] = shapepack_word_slots(int(pack[wi]))
        v: int
        for v in slots:
            if v != TA_SHAPEPACK_END:
                out.append(v)
        if shapepack_word_ends(int(pack[wi])):
            break
    return out
