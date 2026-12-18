"""Idx/allocator and tag constants mirrored from host/shape C.

Live shape objects are slots in a static 10-bit table
(TA_SHAPE_MAX == TA_SD_SLOTS == 1024). Emitters take a struct pointer into
that table, not a PyObject. See host/shape/ta_uilayout.h and
host/shape/ta_shape_draw.h.
"""

from __future__ import annotations

TA_SHAPE_MAX: int = 1024
TA_SD_SLOTS: int = 1024
TA_SHAPE_IDX_BITS: int = 10
TA_SD_REF_BITS: int = 10
TA_SD_LOCKED_MAX: int = 127
TA_UILO_FIELD_MASK: int = 0x3FF
TA_SD_REF_MASK: int = 0x3FF

# Generation / IR tags. Class.enum_value correlates to these C tags / switch cases.
# ContentShape: 1..6. XYShape: 7. Distinct from ta_shape_draw TA_SD_TAG_XY=3.
TA_SHAPE_TAG_NONE: int = 0
TA_SHAPE_TAG_BITMAP: int = 1
TA_SHAPE_TAG_L2R: int = 2
TA_SHAPE_TAG_VIEWPORT: int = 3
TA_SHAPE_TAG_SWAP: int = 4
TA_SHAPE_TAG_T2B: int = 5
TA_SHAPE_TAG_RECOLOR: int = 6
TA_SHAPE_TAG_XY: int = 7

# SwapShape child cap. C: TA_SWAP_MAX in ta_shape_swap.h.
TA_SWAP_MAX: int = 8

# Product title scroll (ta_ws_ui / ta_runtime_cfg). IR millisperpix example
# is 140; product defaults are scroll_ms=40, step=2 (~20 ms per pixel).
TA_KV_DEF_SCROLL_MS: int = 40
TA_KV_DEF_SCROLL_STEP: int = 2
TA_PHASE1_SCROLL_GAP: int = 24
