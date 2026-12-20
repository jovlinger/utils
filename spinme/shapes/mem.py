"""Shape-table memory: static roots and the list of XYShape paint roots.

C twin: ir_bind_static_root_list / ir_collect_xy_roots in
shapes/lib/ta_shape_dispatch.c.

The shape table has 1024 slots. A shape is named by its 10-bit index in
that table. Python _shape_table and C ir_shape_get read the same slots.

Static roots are the table indexes below 64 (indexes 1..63; index 0 is
the empty index used as the shapepack end marker). Garbage collection
starts from these static roots and keeps every shape they reach.

The list of XYShape roots for paint 2b is found by recursive trace
collection from those static roots. It is not a scan of all 1024 slots
for the XYShape tag.

A static root may hold a shapepack, a bit-packed list of shape indexes
(see shapepack.py). The trace reads that list with shapepack_unpack, so
the list ends in the word whose last index is 0. Each index in the list
is followed through the shape it names.

From each visited shape, the trace follows the child indexes stored in
that shape's struct:

  L2RShape and T2BShape: child indexes in pack, read by shapepack_unpack
  ViewportShape and RecolorShape: child_idx
  SwapShape: every child_idx entry
  XYShape: child_idx, its one ContentShape child

Every visited shape whose tag is TA_SHAPE_TAG_XY is added to the result,
once, in the order the trace reaches it. Static roots are visited from
low index to high index. Indexes inside a packed list are visited in
list order, which keeps FollowChrome z-order (low follow slot first).

FollowChrome stores its 10 XYShape indexes, 920..929, as a shapepack on
static root TA_XY_ROOT_LIST_IDX (63). Those XYShapes live above index 63,
and the packed list on the static root is what makes the trace reach them.

The older shape-draw collector ta_sd_gc marks locked asset indexes
1..127 and traces from one caller-supplied root. That locked band is
separate from the static-root range below 64 used here.
"""

from __future__ import annotations

from typing import List, Optional

from .constants import (
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_RECOLOR,
    TA_SHAPE_TAG_SWAP,
    TA_SHAPE_TAG_T2B,
    TA_SHAPE_TAG_VIEWPORT,
    TA_SHAPE_TAG_XY,
)
from .shapepack import shapepack_encode, shapepack_unpack, TA_PACK_TAG_3x10

# Table indexes with idx < 64 are static GC roots.
TA_GC_ROOT_LIMIT: int = 64
# Static root that holds the shapepack of XYShape paint-root indexes.
TA_XY_ROOT_LIST_IDX: int = 63

_static_root_packs: List[Optional[List[int]]] = [None] * TA_GC_ROOT_LIMIT


def bind_static_root_list(root_idx: int, idxs: List[int]) -> int:
    """Store a shapepack of shape indexes on a static root. 0 or -1.

    C twin: ir_bind_static_root_list.
    root_idx must be a static root, 1 <= root_idx < 64.
    """
    i: int = int(root_idx)
    if i <= 0 or i >= TA_GC_ROOT_LIMIT:
        return -1
    words: Optional[List[int]] = shapepack_encode(
        [int(v) for v in idxs], TA_PACK_TAG_3x10, 16
    )
    if words is None:
        return -1
    _static_root_packs[i] = words
    return 0


def clear_static_root_lists() -> None:
    """Drop every shapepack attached to a static root."""
    i: int
    for i in range(TA_GC_ROOT_LIMIT):
        _static_root_packs[i] = None


def static_root_list(root_idx: int) -> List[int]:
    """Shape indexes packed on one static root, via shapepack_unpack."""
    i: int = int(root_idx)
    if i <= 0 or i >= TA_GC_ROOT_LIMIT:
        return []
    return shapepack_unpack(_static_root_packs[i])


def _children(shape: object) -> List[int]:
    """Child shape indexes stored in one shape struct."""
    tag: int = int(getattr(shape, "tag", 0))
    if tag == TA_SHAPE_TAG_L2R or tag == TA_SHAPE_TAG_T2B:
        return shapepack_unpack(getattr(shape, "pack", None))
    if tag in (
        TA_SHAPE_TAG_VIEWPORT,
        TA_SHAPE_TAG_RECOLOR,
        TA_SHAPE_TAG_XY,
    ):
        return [int(getattr(shape, "child_idx", 0))]
    if tag == TA_SHAPE_TAG_SWAP:
        n: int = int(getattr(shape, "n", 0))
        kids: List[int] = list(getattr(shape, "child_idx", []))
        return [int(v) for v in kids[:n]]
    return []


def collect_xy_roots() -> List[int]:
    """XYShape indexes reached by recursive trace from static roots.

    C twin: ir_collect_xy_roots.
    Starts at table indexes 1..63. Follows shapepacks attached to those
    roots and the child indexes inside each reached shape. Returns the
    indexes of reached shapes whose tag is XYShape, in visit order.
    """
    from .shape import shape_table_get

    found: List[int] = []
    seen: List[int] = [0] * TA_SHAPE_MAX

    def visit(idx: int) -> None:
        i: int = int(idx)
        if i <= 0 or i >= TA_SHAPE_MAX or seen[i]:
            return
        seen[i] = 1
        shape: Optional[object] = shape_table_get(i)
        if shape is None:
            return
        if int(getattr(shape, "tag", 0)) == TA_SHAPE_TAG_XY:
            found.append(i)
        child: int
        for child in _children(shape):
            visit(child)

    root: int
    for root in range(1, TA_GC_ROOT_LIMIT):
        listed: int
        for listed in static_root_list(root):
            visit(listed)
        visit(root)
    return found
