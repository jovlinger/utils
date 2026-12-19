"""BitMapShape -- Iteration 1 Python IR (static pack66 pixmap).

Name mangling (1:1):
  Python BitMapShape            <->  C BitMapShape_struct
                                       (twins ta_shape_bitmap_t)
  Python BitMapShape.enum_value <->  C TA_SHAPE_TAG_BITMAP = 1
  Python BitMapShape.update     <->  C BitMapShape_update
  Python BitMapShape.draw       <->  C BitMapShape_draw
  Python BitMapShape.update_c   <->  C emitter in emitters_c.py
  Python BitMapShape.draw_c     <->  C emitter in emitters_c.py

Static bitmaps (glyphs, chrome bake output) do not advance from time_millis.
Dirty is cleared on update entry; draw clears dirty at end of draw phase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Optional

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_BITMAP,
)
from .shape import ContentShape


@dataclass
class BitMapShape(ContentShape):
    """Python IR bitmap. C: BitMapShape_struct / ta_shape_bitmap_t.

    pixels is a w*h list of pack66 words (table-owned in C); not a PyObject
    on device. Slot identity is a 10-bit idx into TA_SHAPE_MAX / TA_SD_SLOTS.
    """

    enum_value: ClassVar[int] = TA_SHAPE_TAG_BITMAP
    c_struct_name: ClassVar[str] = "BitMapShape_struct"
    c_update_name: ClassVar[str] = "BitMapShape_update"
    c_draw_name: ClassVar[str] = "BitMapShape_draw"
    c_dirty_name: ClassVar[str] = "BitMapShape_dirty"
    c_paint_local_name: ClassVar[str] = "BitMapShape_paint_local"
    c_paint_screen_name: ClassVar[str] = "BitMapShape_paint_screen"
    c_clear_dirty_name: ClassVar[str] = "BitMapShape_clear_dirty"

    tag: int = TA_SHAPE_TAG_BITMAP
    dirty: int = 0
    w: int = 0
    h: int = 0
    pixels: Optional[List[int]] = field(default=None)

    def struct_c(self) -> str:
        """Emit BitMapShape_struct -- 1:1 with ta_shape_bitmap_t."""
        return (
            "/* BitMapShape_struct -- 1:1 Python BitMapShape.\n"
            " * Twins ta_shape_bitmap_t (host/shape/ta_uilayout.h).\n"
            f" * Table slot: 10-bit idx, TA_SHAPE_MAX={TA_SHAPE_MAX} "
            f"TA_SD_SLOTS={TA_SD_SLOTS}.\n"
            " */\n"
            "typedef struct BitMapShape_struct {\n"
            "    /* TA_SHAPE_TAG_BITMAP = 1; Class.enum_value */\n"
            "    uint8_t tag;\n"
            "    uint8_t dirty;\n"
            "    uint16_t w;\n"
            "    uint16_t h;\n"
            "    /* w*h pack66; table-owned */\n"
            "    ta_pack66_t *pixels;\n"
            "} BitMapShape_struct;\n"
        )

    def update(self, time_millis: int) -> None:
        """Static bitmap: clear dirty on entry; time does not mutate fields."""
        _ = time_millis
        self.dirty = 0

    def draw(self) -> None:
        """Stub draw. Clears dirty at end of draw phase."""
        self.dirty = 0


from .emitters_c import install_bitmap  # noqa: E402

install_bitmap(BitMapShape)
ContentShape.register(BitMapShape)
