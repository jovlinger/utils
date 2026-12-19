"""Shape -- Python IR base. C twin: Shape_struct.

Name mangling (1:1):
  Python Shape              <->  C Shape_struct
  Python ContentShape       <->  C content bake tags (TA_SHAPE_TAG 1..6)
  Python XYShape            <->  C TA_SHAPE_TAG_XY = 7 (not TA_SD_TAG_XY=3)
  Python Shape.enum_value   <->  C tag / switch case (TA_SHAPE_TAG_*)
  Python Shape.update       <->  C Shape_update (per subclass)
  Python Shape.draw         <->  C Shape_draw   (per subclass)
  Python Shape.update_c     <->  C emitter (loaded from emitters_c.py)
  Python Shape.draw_c       <->  C emitter (loaded from emitters_c.py)
  Python Shape.any_dirty    <->  C *_dirty (field is named dirty; Python
                                   cannot use a method of the same name)
  Python Shape.dirty_c      <->  C emitter (loaded from emitters_c.py)
  Python Shape.paint_local  <->  C *_paint_local (paint 2a; stay dirty)
  Python Shape.paint_screen <->  C *_paint_screen (paint 2b; XY only)
  Python Shape.clear_dirty  <->  C *_clear_dirty (after 2b)
  Python Shape.paint_local_c / paint_screen_c / clear_dirty_c
                            <->  C emitters (loaded from emitters_c.py)
  Python Shape.dispatch_update <->  C Shape_update_dispatch (generated switch)
  Python Shape.dispatch_draw   <->  C Shape_draw_dispatch (generated switch)
  Python Shape.dispatch_dirty  <->  C Shape_dirty_dispatch (assembled dirty())
  Python Shape.dispatch_paint_local <->  C Shape_paint_local_dispatch
  Python Shape.dispatch_paint_screen <->  C Shape_paint_screen_dispatch
  Python Shape.dispatch_clear_dirty <->  C Shape_clear_dirty_dispatch
  Python Shape.emit_*_dispatch_c <->  C emitters in emitters_c.py

Hierarchy: ContentShape (local pixmap bake) vs XYShape (absolute panel
place). Separate registries so generated dispatch cannot quietly allow
XY-in-L2R. Shape.walk_registered is the union; ContentShape.walk_registered
and XYShape.walk_registered stay split (dirty_c hook uses the same split).

Only XYShapes reach paint 2b screen. Content composites
(L2R/Viewport/T2B/Recolor/Swap) accept ContentShape children only.
Paint 2a bakes dirty local pixmaps and leaves dirty set; 2b writes
XY roots to glass; then clear_dirty walks like dirty().

Dirty is a shape field (uint8_t dirty on every ta_shape_*_t): cleared on
update entry, set if the shape changed, cleared at end of draw. update does
not return dirty/bool. draw has no time_millis.

Target 1.5 query: Shape.dispatch_dirty(shape) / any_dirty() -- leaf reads
the dirty bit; content composites recurse any via the 10-bit slot table;
Swap follows the selected child; XY is dirty if its place bit is set or
its one ContentShape child is. dirty_c emits C *_dirty, assembled into
Shape_dirty_dispatch (C dirty()). ContentShape vs XYShape walk_for_dirty
keeps XY out of content recursion.
"""

from __future__ import annotations

from typing import ClassVar, List, Optional, Sequence, Tuple, Type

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
    c_dirty_name: ClassVar[str] = "Shape_dirty"
    c_paint_local_name: ClassVar[str] = "Shape_paint_local"
    c_paint_screen_name: ClassVar[str] = "Shape_paint_screen"
    c_clear_dirty_name: ClassVar[str] = "Shape_clear_dirty"

    _registry: ClassVar[List[Type["Shape"]]] = []
    # 10-bit idx table for recursive any_dirty (C: ir_shape_at / bind).
    _slots: ClassVar[List[Optional["Shape"]]] = [None] * TA_SHAPE_MAX

    @classmethod
    def register(cls, shape_cls: Type["Shape"]) -> Type["Shape"]:
        """Register a leaf for the matching split registry.

        Shape.register routes ContentShape leaves to ContentShape.register.
        XY leaves call XYShape.register (xy.py). Do not mix the lists.
        """
        if not issubclass(shape_cls, cls):
            raise TypeError(f"{shape_cls!r} is not a {cls.__name__} subclass")
        if int(shape_cls.enum_value) == int(TA_SHAPE_TAG_NONE):
            raise ValueError(f"cannot register {shape_cls.__name__} base")
        if cls is Shape:
            if issubclass(shape_cls, ContentShape) and shape_cls is not ContentShape:
                return ContentShape.register(shape_cls)
            raise TypeError(
                f"{shape_cls.__name__} is not a ContentShape leaf; "
                "XY leaves use XYShape.register"
            )
        if shape_cls not in cls._registry:
            cls._registry.append(shape_cls)
        return shape_cls

    @classmethod
    def walk_registered(cls) -> List[Type["Shape"]]:
        """Walk registered leaves, stable by enum_value then name.

        Shape: union of ContentShape + XYShape registries (overall dispatch).
        ContentShape / XYShape: that split only (bake vs paint 2b).
        Skips enum_value TA_SHAPE_TAG_NONE.
        """
        if cls is Shape:
            leaves: List[Type[Shape]] = (
                list(ContentShape.walk_registered())
                + list(XYShapeBase.walk_registered())
            )
            return sorted(leaves, key=lambda c: (int(c.enum_value), c.__name__))
        leaves = [
            c
            for c in cls._registry
            if int(c.enum_value) != int(TA_SHAPE_TAG_NONE)
        ]
        return sorted(leaves, key=lambda c: (int(c.enum_value), c.__name__))

    @classmethod
    def walk_for_dirty(cls) -> List[Type["Shape"]]:
        """Registry for dirty_c / dispatch_dirty. Same split as update/draw.

        Content composites must walk ContentShape.walk_for_dirty, never the
        Shape union -- otherwise generated dirty() could treat XY as an L2R
        child. XY query follows the one content child plus its own place bit.
        """
        return cls.walk_registered()

    @classmethod
    def bind_slot(cls, idx: int, shape: Optional["Shape"]) -> None:
        """Place a shape in the 10-bit IR table (C: ir_shape_table_bind)."""
        i: int = int(idx)
        if i < 0 or i >= int(TA_SHAPE_MAX):
            raise IndexError(f"shape slot {i} out of 10-bit table")
        Shape._slots[i] = shape

    @classmethod
    def slot_at(cls, idx: int) -> Optional["Shape"]:
        """C: ir_shape_at. None if idx is out of range or empty."""
        i: int = int(idx)
        if i < 0 or i >= int(TA_SHAPE_MAX):
            return None
        return Shape._slots[i]

    @classmethod
    def clear_slots(cls) -> None:
        """Drop every table entry (tests). Does not shrink TA_SHAPE_MAX."""
        i: int
        for i in range(int(TA_SHAPE_MAX)):
            Shape._slots[i] = None

    @classmethod
    def dispatch_update(cls, shape: Optional["Shape"], time_millis: int) -> None:
        """Python SoT for Shape_update_dispatch. C follows this.

        Switch on shape.tag == Class.enum_value; call that class's update.
        Unknown tag is a no-op. Does not return dirty.
        ContentShape.dispatch_update walks content only; XYShapeBase the XY
        registry; Shape the union.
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
        """Python SoT for Shape_draw_dispatch. C follows this. No time_millis.

        Legacy per-class draw stub (clears dirty). Target paint uses
        dispatch_paint_local (2a) and XYShapeBase.dispatch_paint_screen (2b).
        """
        if shape is None:
            return
        tag: int = int(shape.tag)
        for leaf in cls.walk_registered():
            if tag == int(leaf.enum_value):
                shape.draw()
                return

    @classmethod
    def dispatch_dirty(cls, shape: Optional["Shape"]) -> int:
        """Python SoT for Shape_dirty_dispatch. C assembled dirty().

        Switch on shape.tag == Class.enum_value; call that class's any_dirty.
        Unknown tag / None -> 0. ContentShape walks content only; XYShapeBase
        the XY registry; Shape the union. Composites recurse via slot_at.
        """
        if shape is None:
            return 0
        tag: int = int(shape.tag)
        for leaf in cls.walk_for_dirty():
            if tag == int(leaf.enum_value):
                return int(shape.any_dirty())
        return 0

    @classmethod
    def dispatch_paint_local(cls, shape: Optional["Shape"]) -> None:
        """Python SoT for ContentShape_paint_local_dispatch (paint 2a).

        Local pixmap bake only. No glass. Leaves dirty set.
        ContentShape walks content; XYShapeBase bakes the one child.
        """
        if shape is None:
            return
        tag: int = int(shape.tag)
        for leaf in cls.walk_registered():
            if tag == int(leaf.enum_value):
                shape.paint_local()
                return

    @classmethod
    def dispatch_paint_screen(
        cls,
        shape: Optional["Shape"],
        pushes: Optional[List[Tuple[int, int, int, int, int]]] = None,
    ) -> None:
        """Python SoT for XYShape_paint_screen_dispatch (paint 2b).

        Only XYShapeBase registry reaches the screen. Content tags are a no-op.
        """
        if shape is None:
            return
        tag: int = int(shape.tag)
        for leaf in cls.walk_registered():
            if tag == int(leaf.enum_value):
                shape.paint_screen(pushes if pushes is not None else [])
                return

    @classmethod
    def dispatch_clear_dirty(cls, shape: Optional["Shape"]) -> None:
        """Clear dirty after paint 2b. Recurses like dirty()."""
        if shape is None:
            return
        tag: int = int(shape.tag)
        for leaf in cls.walk_for_dirty():
            if tag == int(leaf.enum_value):
                shape.clear_dirty()
                return

    def any_dirty(self) -> int:
        """Target 1.5 query. Leaf default: read the dirty bit.

        Named any_dirty because the uint8 field is already `dirty` (Python
        cannot host a method of the same name). C function is *_dirty.
        """
        return 1 if int(self.dirty) else 0

    def paint_local(self) -> None:
        """Paint 2a: dirty local pixmap only. No glass. Leaves dirty set.

        Leaf default: skip if not any_dirty, count a bake hit, stay dirty.
        Composites override to recurse first (Swap: selected child only).
        """
        if not int(self.any_dirty()):
            return
        self.local_bake_hits = int(getattr(self, "local_bake_hits", 0)) + 1

    def paint_screen(
        self, pushes: List[Tuple[int, int, int, int, int]]
    ) -> None:
        """Paint 2b: only XYShape overrides this. Content is a no-op."""
        _ = pushes
        return

    def clear_dirty(self) -> None:
        """End of paint: clear this shape's dirty bit (composites recurse)."""
        self.dirty = 0

    def paint_local_c(self) -> str:
        """Stub 2a emitter: skip if not dirty; local bake; stay dirty."""
        name = self.c_paint_local_name
        st = self.c_struct_name
        dirty_fn = self.c_dirty_name
        cls = type(self).__name__
        enum = f"{cls}_enum_value"
        return (
            f"/* {name} -- 1:1 with Python {cls}.paint_local (leaf 2a). */\n"
            f"#ifndef {enum}\n"
            f"#define {enum} {int(type(self).enum_value)}\n"
            "#endif\n"
            "\n"
            f"void {name}(void *self)\n"
            "{\n"
            f"    {st} *s = ({st} *)self;\n"
            "    if (s == NULL) {\n"
            "        return;\n"
            "    }\n"
            f"    if (!{dirty_fn}(self)) {{\n"
            "        return;\n"
            "    }\n"
            "    /* local pixmap bake; stay dirty */\n"
            "}\n"
        )

    def paint_screen_c(self) -> str:
        """Stub 2b emitter: content no-op (XY overrides)."""
        name = self.c_paint_screen_name
        cls = type(self).__name__
        return (
            f"/* {name} -- 1:1 with Python {cls}.paint_screen (content no-op). */\n"
            f"void {name}(void *self)\n"
            "{\n"
            "    (void)self;\n"
            "}\n"
        )

    def clear_dirty_c(self) -> str:
        """Stub clear-dirty emitter: leaf writes dirty = 0."""
        name = self.c_clear_dirty_name
        st = self.c_struct_name
        cls = type(self).__name__
        enum = f"{cls}_enum_value"
        return (
            f"/* {name} -- 1:1 with Python {cls}.clear_dirty (leaf). */\n"
            f"#ifndef {enum}\n"
            f"#define {enum} {int(type(self).enum_value)}\n"
            "#endif\n"
            "\n"
            f"void {name}(void *self)\n"
            "{\n"
            f"    {st} *s = ({st} *)self;\n"
            "    if (s == NULL) {\n"
            "        return;\n"
            "    }\n"
            "    s->dirty = 0;\n"
            "}\n"
        )

    def struct_c(self) -> str:
        """Emit the C typedef isomorphic to this class (common header only)."""
        return (
            "/* Shape_struct -- 1:1 Python Shape (common table-slot header).\n"
            " * Twins the first two fields of every ta_shape_*_t.\n"
            f" * Table: TA_SHAPE_MAX={TA_SHAPE_MAX} TA_SD_SLOTS={TA_SD_SLOTS} "
            "(10-bit idx).\n"
            " * ContentShape vs XYShape: separate registries; only XY reaches\n"
            " * paint 2b. See ir_content_reject_xy_tag.\n"
            " */\n"
            "typedef struct Shape_struct {\n"
            "    /* Class.enum_value / TA_SHAPE_TAG_* */\n"
            "    uint8_t tag;\n"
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

    def dirty_c(self) -> str:
        """Stub dirty emitter: leaf reads the dirty bit, int return."""
        name = self.c_dirty_name
        st = self.c_struct_name
        cls = type(self).__name__
        enum = f"{cls}_enum_value"
        return (
            f"/* {name} -- 1:1 with Python {cls}.any_dirty (leaf bit). */\n"
            f"#ifndef {enum}\n"
            f"#define {enum} {int(type(self).enum_value)}\n"
            "#endif\n"
            "\n"
            f"int {name}(void *self)\n"
            "{\n"
            f"    {st} *s = ({st} *)self;\n"
            "    if (s == NULL) {\n"
            "        return 0;\n"
            "    }\n"
            "    return s->dirty != 0;\n"
            "}\n"
        )


class ContentShape(Shape):
    """Local pixmap builder (BitMap, L2R, Viewport, T2B, Recolor, Swap, ...).

    Bake only (paint 2a). May nest in content composites per parent rules.
    Cannot be a paint 2b root. XYShape is not a ContentShape.
    """

    _registry: ClassVar[List[Type[Shape]]] = []
    c_struct_name: ClassVar[str] = "ContentShape_struct"


class XYShapeBase(Shape):
    """Tagged base for absolute-place shapes that reach paint 2b.

    Concrete leaf is xy.XYShape. Kept here so Shape.walk_registered can
    union registries without importing xy.py (import cycle).
    """

    _registry: ClassVar[List[Type[Shape]]] = []
    c_struct_name: ClassVar[str] = "XYShape_struct"


def content_child_any_dirty(idx: int) -> int:
    """Recurse into a ContentShape slot. XY in a content idx is 0."""
    return int(ContentShape.dispatch_dirty(Shape.slot_at(idx)))


def content_child_paint_local(idx: int) -> None:
    """Paint 2a into a ContentShape slot."""
    ContentShape.dispatch_paint_local(Shape.slot_at(idx))


def content_child_clear_dirty(idx: int) -> None:
    """Clear dirty on a ContentShape slot after paint 2b."""
    ContentShape.dispatch_clear_dirty(Shape.slot_at(idx))


def require_content_child(child: object, parent: str) -> ContentShape:
    """Hard error unless child is a ContentShape (rejects XYShape).

    L2R / Viewport / T2B / Recolor / Swap pack or bind through this.
    """
    if not isinstance(child, ContentShape):
        got: str = type(child).__name__ if child is not None else "None"
        raise TypeError(
            f"{parent} child must be ContentShape; XYShape cannot nest in "
            f"L2R/Viewport/T2B/Recolor/Swap (got {got})"
        )
    return child


# Class defs load emitters to add emit_*_dispatch_c (not defined above).
from .emitters_c import install_dispatch  # noqa: E402

install_dispatch(Shape)
install_dispatch(ContentShape)
install_dispatch(XYShapeBase)
