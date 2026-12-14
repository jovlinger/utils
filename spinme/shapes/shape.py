"""Shape -- Python IR base. C twin: Shape_struct.

Name mangling (1:1):
  Python Shape              <->  C Shape_struct
  Python Shape.enum_value   <->  C tag / switch case (TA_SHAPE_TAG_*)
  Python Shape.update       <->  C Shape_update (per subclass)
  Python Shape.draw         <->  C Shape_draw   (per subclass)
  Python Shape.update_c     <->  C emitter (loaded from emitters_c.py)
  Python Shape.draw_c       <->  C emitter (loaded from emitters_c.py)
  Python Shape.dispatch_update <->  C Shape_update_dispatch (generated switch)
  Python Shape.dispatch_draw   <->  C Shape_draw_dispatch (generated switch)
  Python Shape.emit_*_dispatch_c <->  C emitters in emitters_c.py

Hierarchy walk: Shape.register / walk_registered feed emit_update_dispatch_c
and emit_draw_dispatch_c. C library thin wrappers (ta_shape_update /
ta_shape_draw) live in shapes/lib/ta_shape_dispatch.c.

Dirty is a shape field (uint8_t dirty on every ta_shape_*_t): cleared on
update entry, set if the shape changed, cleared at end of draw. update does
not return dirty/bool. draw has no time_millis.
"""

from __future__ import annotations

from typing import ClassVar, List, Optional, Type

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

    _registry: ClassVar[List[Type["Shape"]]] = []

    @classmethod
    def register(cls, shape_cls: Type["Shape"]) -> Type["Shape"]:
        """Register a leaf shape class for dispatch generation.

        Iteration 2 wires ViewportShape. Other library classes join as they
        call register (WI B).
        """
        if shape_cls is cls:
            raise ValueError("cannot register Shape base")
        if not issubclass(shape_cls, cls):
            raise TypeError(f"{shape_cls!r} is not a Shape subclass")
        if shape_cls not in cls._registry:
            cls._registry.append(shape_cls)
        return shape_cls

    @classmethod
    def walk_registered(cls) -> List[Type["Shape"]]:
        """Walk registered Shape subclasses, stable by enum_value then name.

        Skips enum_value TA_SHAPE_TAG_NONE. This list is the switch body.
        """
        leaves: List[Type[Shape]] = [
            c
            for c in cls._registry
            if int(c.enum_value) != int(TA_SHAPE_TAG_NONE)
        ]
        return sorted(leaves, key=lambda c: (int(c.enum_value), c.__name__))

    @classmethod
    def dispatch_update(cls, shape: Optional["Shape"], time_millis: int) -> None:
        """Python SoT for Shape_update_dispatch. C follows this.

        Switch on shape.tag == Class.enum_value; call that class's update.
        Unknown tag is a no-op. Does not return dirty.
        """
        if shape is None:
            return
        tag: int = int(shape.tag)
        for leaf in cls.walk_registered():
            if tag == int(leaf.enum_value):
                shape.update(time_millis)
                return

    @classmethod
    def dispatch_draw(cls, shape: Optional["Shape"]) -> None:
        """Python SoT for Shape_draw_dispatch. C follows this. No time_millis."""
        if shape is None:
            return
        tag: int = int(shape.tag)
        for leaf in cls.walk_registered():
            if tag == int(leaf.enum_value):
                shape.draw()
                return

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


# Class defs load emitters to add emit_*_dispatch_c (not defined above).
from .emitters_c import install_dispatch  # noqa: E402

install_dispatch(Shape)
