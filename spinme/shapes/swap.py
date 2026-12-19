"""SwapShape -- Iteration 1 Python IR (n same-size children; show one).

Name mangling (1:1):
  Python SwapShape            <->  C SwapShape_struct
                                    (twins ta_shape_swap_t)
  Python SwapShape.enum_value <->  C TA_SHAPE_TAG_SWAP = 4
  Python SwapShape.update     <->  C SwapShape_update
  Python SwapShape.draw       <->  C SwapShape_draw
  Python SwapShape.update_c   <->  C emitter in emitters_c.py
  Python SwapShape.draw_c     <->  C emitter in emitters_c.py
  Python SwapShape.bind       <->  C ta_shape_swap_bind (Python only)
  Python SwapShape.set_active <->  C ta_shape_swap_set_active (Python only)
  Python SwapShape.active_idx <->  C ta_shape_swap_active_idx (Python only)

Binds 1..TA_SWAP_MAX equal-size children that have pixels and aliases
pixels to the active child. set_active rebinds and marks dirty. Swap does
not advance from time_millis (active index is static until an app rewrite).
Dirty is cleared on update entry; draw clears dirty at end of draw phase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Mapping, Optional, Protocol, Sequence

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_SWAP,
    TA_SWAP_MAX,
)
from .shape import (
    ContentShape,
    Shape,
    content_child_any_dirty,
    content_child_clear_dirty,
    content_child_paint_local,
    require_content_child,
)


class _PixmapChild(Protocol):
    w: int
    h: int
    pixels: Optional[Sequence[int]]


def _child_idx_slot() -> List[int]:
    return [0] * TA_SWAP_MAX


@dataclass
class SwapShape(ContentShape):
    """Python IR swap. C: SwapShape_struct / ta_shape_swap_t.

    pixels is aliased to the active child's pixels after bind (table-owned
    in C); not a PyObject on device. Slot identity is a 10-bit idx into
    TA_SHAPE_MAX / TA_SD_SLOTS.
    """

    enum_value: ClassVar[int] = TA_SHAPE_TAG_SWAP
    c_struct_name: ClassVar[str] = "SwapShape_struct"
    c_update_name: ClassVar[str] = "SwapShape_update"
    c_draw_name: ClassVar[str] = "SwapShape_draw"
    c_dirty_name: ClassVar[str] = "SwapShape_dirty"
    c_paint_local_name: ClassVar[str] = "SwapShape_paint_local"
    c_paint_screen_name: ClassVar[str] = "SwapShape_paint_screen"
    c_clear_dirty_name: ClassVar[str] = "SwapShape_clear_dirty"

    tag: int = TA_SHAPE_TAG_SWAP
    dirty: int = 0
    w: int = 0
    h: int = 0
    pixels: Optional[List[int]] = field(default=None)
    n: int = 0
    active: int = 0
    child_idx: List[int] = field(default_factory=_child_idx_slot)

    def struct_c(self) -> str:
        """Emit SwapShape_struct -- 1:1 with ta_shape_swap_t."""
        return (
            "/* SwapShape_struct -- 1:1 Python SwapShape.\n"
            " * Twins ta_shape_swap_t (host/shape/ta_shape_swap.h).\n"
            f" * Table slot: 10-bit idx, TA_SHAPE_MAX={TA_SHAPE_MAX} "
            f"TA_SD_SLOTS={TA_SD_SLOTS}.\n"
            " */\n"
            "typedef struct SwapShape_struct {\n"
            "    /* TA_SHAPE_TAG_SWAP = 4; Class.enum_value */\n"
            "    uint8_t tag;\n"
            "    uint8_t dirty;\n"
            "    uint16_t w;\n"
            "    uint16_t h;\n"
            "    /* aliased to active child after bind */\n"
            "    ta_pack66_t *pixels;\n"
            "    unsigned n;\n"
            "    unsigned active;\n"
            "    /* ContentShape; XY rejected */\n"
            f"    unsigned child_idx[{TA_SWAP_MAX}];\n"
            "} SwapShape_struct;\n"
        )

    def check_content_children(self, table: Mapping[int, object]) -> None:
        """Type-check bound idxs. Raises TypeError if any child is XYShape."""
        i: int
        for i in range(int(self.n)):
            if i >= len(self.child_idx):
                break
            ch: Optional[object] = table.get(int(self.child_idx[i]))
            if isinstance(ch, Shape):
                require_content_child(ch, "Swap")

    def bind(self, table: Mapping[int, _PixmapChild]) -> int:
        """1:1 ta_shape_swap_bind. Sets w/h; aliases pixels. 0 or -1."""
        if self.tag != TA_SHAPE_TAG_SWAP:
            return -1
        if self.n == 0 or self.n > TA_SWAP_MAX or self.active >= self.n:
            return -1
        if len(self.child_idx) < self.n:
            return -1

        def child_bitmap(idx: int) -> Optional[_PixmapChild]:
            ch: Optional[_PixmapChild] = table.get(idx)
            if isinstance(ch, Shape):
                require_content_child(ch, "Swap")
            if (
                ch is None
                or ch.pixels is None
                or int(ch.w) == 0
                or int(ch.h) == 0
            ):
                return None
            return ch

        first: Optional[_PixmapChild] = child_bitmap(int(self.child_idx[0]))
        if first is None:
            return -1
        i: int
        for i in range(1, self.n):
            ch = child_bitmap(int(self.child_idx[i]))
            if ch is None:
                return -1
            if int(ch.w) != int(first.w) or int(ch.h) != int(first.h):
                return -1
        active_ch: Optional[_PixmapChild] = child_bitmap(
            int(self.child_idx[self.active])
        )
        if active_ch is None:
            return -1
        self.w = int(active_ch.w)
        self.h = int(active_ch.h)
        # Alias the child's pixel list (C: swap->pixels = first->pixels).
        self.pixels = active_ch.pixels  # type: ignore[assignment]
        return 0

    def set_active(
        self, active: int, table: Mapping[int, _PixmapChild]
    ) -> int:
        """1:1 ta_shape_swap_set_active. Marks dirty and rebinds. 0 or -1."""
        if self.tag != TA_SHAPE_TAG_SWAP or active >= self.n:
            return -1
        self.active = active
        self.dirty = 1
        return self.bind(table)

    def active_idx(self) -> int:
        """1:1 ta_shape_swap_active_idx. 0 if unbound."""
        if self.n == 0 or self.active >= self.n:
            return 0
        if len(self.child_idx) <= self.active:
            return 0
        return int(self.child_idx[self.active])

    def update(self, time_millis: int) -> None:
        """Static swap: clear dirty on entry; time does not mutate fields."""
        _ = time_millis
        self.dirty = 0

    def draw(self) -> None:
        """Stub draw. Clears dirty at end of draw phase."""
        self.dirty = 0

    def any_dirty(self) -> int:
        """Own dirty bit, else follow the selected child only (not any)."""
        if int(self.dirty):
            return 1
        if self.n == 0 or self.active >= self.n:
            return 0
        if self.active >= len(self.child_idx):
            return 0
        return content_child_any_dirty(int(self.child_idx[self.active]))

    def _selected_idx(self) -> int:
        if self.n == 0 or self.active >= self.n:
            return -1
        if self.active >= len(self.child_idx):
            return -1
        return int(self.child_idx[self.active])

    def paint_local(self) -> None:
        """Paint 2a: selected child only, then swap bake. Stay dirty."""
        if not int(self.any_dirty()):
            return
        sel: int = self._selected_idx()
        if sel >= 0:
            content_child_paint_local(sel)
        self.local_bake_hits = int(getattr(self, "local_bake_hits", 0)) + 1

    def clear_dirty(self) -> None:
        """Clear selected child only (idle children keep dirty)."""
        sel: int = self._selected_idx()
        if sel >= 0:
            content_child_clear_dirty(sel)
        self.dirty = 0


from .emitters_c import install_swap  # noqa: E402

install_swap(SwapShape)
ContentShape.register(SwapShape)
