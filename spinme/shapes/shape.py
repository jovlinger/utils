"""Shape -- Python IR base. C twin: Shape_struct.

Name mangling (1:1):
  Python Shape              <->  C Shape_struct
  Python Shape.enum_value   <->  C tag / switch case (TA_SHAPE_TAG_*)
  Python Shape.update       <->  C Shape_update (per subclass)
  Python Shape.draw         <->  C Shape_draw   (per subclass)
  Python Shape.update_c     <->  C emitter (loaded from emitters_c.py)
  Python Shape.draw_c       <->  C emitter (loaded from emitters_c.py)

Hierarchy walk that emits core update/draw dispatch switches is Iteration 2.
This module is the stub those emitters will walk.

Dirty is a shape field (uint8_t dirty on every ta_shape_*_t): cleared on
update entry, set if the shape changed, cleared at end of draw. update does
not return dirty/bool. draw has no time_millis.
"""

from __future__ import annotations

from typing import ClassVar

from .constants import TA_SD_SLOTS, TA_SHAPE_MAX, TA_SHAPE_TAG_NONE


class Shape:
    """Common header of a static table slot (tag + dirty).

    C: typedef struct Shape_struct { uint8_t tag; uint8_t dirty; } Shape_struct;
    Packing spirit matches the first two fields of every ta_shape_*_t.
    Slot identity is a 10-bit idx into g_shapes[TA_SHAPE_MAX] /
    ta_sd table[TA_SD_SLOTS] -- both 1024. Zero Python runtime on device.
    """

    enum_value: ClassVar[int] = TA_SHAPE_TAG_NONE
    c_struct_name: ClassVar[str] = "Shape_struct"
    c_update_name: ClassVar[str] = "Shape_update"
    c_draw_name: ClassVar[str] = "Shape_draw"

    def struct_c(self) -> str:
        """Emit the C typedef isomorphic to this class (common header only)."""
        return (
            "/* Shape_struct -- 1:1 Python Shape (common table-slot header).\n"
            " * Twins the first two fields of every ta_shape_*_t.\n"
            f" * Table: TA_SHAPE_MAX={TA_SHAPE_MAX} TA_SD_SLOTS={TA_SD_SLOTS} "
            "(10-bit idx).\n"
            " */\n"
            "typedef struct Shape_struct {\n"
            "    uint8_t tag;   /* Class.enum_value / TA_SHAPE_TAG_* */\n"
            "    uint8_t dirty;\n"
            "} Shape_struct;\n"
        )

    def update(self, time_millis: int) -> None:
        """Per-class update(self, time_millis). Does not return dirty."""
        raise NotImplementedError(
            f"{type(self).__name__}.update: per-class; "
            "Iteration 1 exemplar is ViewportShape"
        )

    def draw(self) -> None:
        """Per-class draw(self). No time_millis. Clears dirty at end."""
        raise NotImplementedError(
            f"{type(self).__name__}.draw: per-class; "
            "Iteration 1 exemplar is ViewportShape"
        )

    def update_c(self) -> str:
        """Emit the whole non-templated C update procedure for this class.

        Subclasses bind a real emitter from emitters_c.py. Base has no update.
        """
        raise NotImplementedError(
            f"{type(self).__name__}.update_c: per-class emitter; "
            "Iteration 1 exemplar is ViewportShape"
        )

    def draw_c(self) -> str:
        """Stub draw emitter: cast to class struct, clear dirty, void return."""
        name = self.c_draw_name
        st = self.c_struct_name
        cls = type(self).__name__
        return (
            f"/* {name} -- 1:1 with Python {cls}.draw (stub). */\n"
            f"void {name}(void *self)\n"
            "{\n"
            f"    {st} *s = ({st} *)self;\n"
            "    if (s == NULL) {\n"
            "        return;\n"
            "    }\n"
            "    s->dirty = 0;\n"
            "}\n"
        )
