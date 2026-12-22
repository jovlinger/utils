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
  Python update_all            <->  C update_all (generated switch over the table)
  Python draw_all              <->  C draw_all (generated switch over the table)
  Python is_dirty              <->  C is_dirty (dirty query for one shape)
  Python Shape.dispatch_paint_local <->  C Shape_paint_local_dispatch
  Python Shape.dispatch_paint_screen <->  C Shape_paint_screen_dispatch
  Python Shape.dispatch_clear_dirty <->  C Shape_clear_dirty_dispatch
  Python Shape.emit_*_dispatch_c <->  C emitters in emitters_c.py

Hierarchy: ContentShape (local pixmap bake) vs XYShape (absolute panel
place). Every shape class is recorded in one global list, shape_classes.
register_shape_class checks that the class is a subclass of Shape and
upserts it into that list. The generator reads the list to write one
switch case per shape class. A content switch uses the classes in that
list that are subclasses of ContentShape, so it has no case for XYShape.
XYShape is a subclass of XYShapeBase and is not a subclass of ContentShape.
The dirty switch uses the same global list.

The global list shape_classes contains shape classes used while
generating C switches. It is not a list of shape objects. Lists of
shape objects, such as the children of an L2RShape or the XYShape roots
of paint, are shapepacks:
arrays of 32-bit words that pack shape-table indexes into bits. See
shapepack.py and mem.py.

Only XYShapes reach paint 2b screen. Content composites
(L2R/Viewport/T2B/Recolor/Swap) accept ContentShape children only.
Paint 2a bakes dirty local pixmaps and leaves dirty set; 2b writes
XY roots to glass; then clear_dirty walks like dirty().

Dirty is a shape field (uint8_t dirty on every ta_shape_*_t): cleared on
update entry, set if the shape changed, cleared at end of draw. update does
not return dirty/bool. draw has no time_millis.

Dirty query: is_dirty(shape) / any_dirty() -- leaf reads
the dirty bit; content composites recurse any via the 10-bit slot table;
Swap follows the selected child; XY is dirty if its place bit is set or
its one ContentShape child is. dirty_c emits C *_dirty, assembled into
is_dirty. update_all, draw_all, and is_dirty are module-level functions.
update_all and draw_all take no shape argument and visit every shape
stored in the shape table. is_dirty takes one shape.
Content switches select subclasses of ContentShape from shape_classes,
which keeps XYShape out of content recursion.
"""

from __future__ import annotations
from .c_docstrings import annotate_c_docstrings

from dataclasses import field
from pathlib import Path
from typing import (
    Any,
    Callable,
    ClassVar,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Type,
)

# One file defines each struct. C includes this header. Python gives the
# same header text to cffi, and cffi reports the fields.
STRUCT_HEADER: Path = Path(__file__).resolve().parent / "lib" / "ta_shape_dispatch.h"

_SHAPE_FFI: Any = None


def struct_snippet(struct_name: str) -> str:
    """Return the comment and typedef text of struct_name from STRUCT_HEADER.

    This copies the comment and the typedef. It does not interpret the
    fields. cffi reads the fields in struct_fields.
    """
    text: str = STRUCT_HEADER.read_text(encoding="ascii")
    start: int = text.find(f"typedef struct {struct_name}")
    if start < 0:
        raise KeyError(f"{struct_name} is not defined in {STRUCT_HEADER}")
    end_token: str = f"}} {struct_name};"
    end: int = text.find(end_token, start)
    if end < 0:
        raise KeyError(f"{struct_name} is not defined in {STRUCT_HEADER}")
    before: str = text[:start].rstrip()
    comment_prefix: str = f"/* {struct_name} "
    if before.endswith("*/"):
        comment_start: int = before.rfind("/*")
        comment: str = before[comment_start:] if comment_start >= 0 else ""
        if comment_start >= 0 and comment.startswith(comment_prefix):
            start = comment_start
    return text[start : end + len(end_token)] + "\n"


def _shape_cdef() -> str:
    """C declarations cffi can read from the shared shape header."""
    text: str = STRUCT_HEADER.read_text(encoding="ascii")
    start: int = text.find("typedef struct BitMapShape_struct")
    if start < 0:
        raise KeyError(f"shape structs are not defined in {STRUCT_HEADER}")
    body: str = text[start:]
    endif_at: int = body.rfind("#endif")
    if endif_at >= 0:
        body = body[:endif_at]
    return (
        "typedef unsigned char uint8_t;\n"
        "typedef unsigned short uint16_t;\n"
        "typedef short int16_t;\n"
        "typedef unsigned int uint32_t;\n"
        "typedef int int32_t;\n"
        "typedef signed char int8_t;\n"
        "typedef unsigned long size_t;\n"
        "typedef uint32_t ta_pack66_t;\n"
        "typedef union Shape Shape;\n"
        + body
    )


def _shape_ffi() -> Any:
    """Return the cffi parser loaded with the shared shape header."""
    global _SHAPE_FFI
    if _SHAPE_FFI is None:
        from cffi import FFI

        ffi: Any = FFI()
        ffi.cdef(_shape_cdef())
        _SHAPE_FFI = ffi
    return _SHAPE_FFI


def struct_fields(struct_name: str) -> List[Tuple[str, bool, Optional[int]]]:
    """Return (name, pointer, array_len) for each field cffi reads."""
    ctype: Any = _shape_ffi().typeof(struct_name)
    found: List[Tuple[str, bool, Optional[int]]] = []
    fname: str
    fdecl: Any
    for fname, fdecl in ctype.fields:
        ftype: Any = fdecl.type
        array_len: Optional[int] = None
        if ftype.kind == "array":
            array_len = int(ftype.length)
        found.append((str(fname), ftype.kind == "pointer", array_len))
    return found


def shared_struct(
    defaults: Optional[Mapping[str, Any]] = None,
    factories: Optional[Mapping[str, Callable[[], Any]]] = None,
) -> Callable[[Type[Any]], Type[Any]]:
    """Give a Python class the fields cffi reads from STRUCT_HEADER.

    Apply this decorator under @dataclass, so dataclass builds its
    constructor from those fields. defaults and factories set initial
    values; they do not add fields. Fields already declared on the class
    that are absent from the struct stay as Python-only attributes.
    """
    default_values: Mapping[str, Any] = defaults or {}
    factory_values: Mapping[str, Callable[[], Any]] = factories or {}

    def decorate(cls: Type[Any]) -> Type[Any]:
        struct_name: str = cls.c_struct_name
        annotations: Dict[str, Any] = dict(getattr(cls, "__annotations__", {}))
        ordered: Dict[str, Any] = {}
        item: Tuple[str, bool, Optional[int]]
        for item in struct_fields(struct_name):
            field_name: str = item[0]
            pointer: bool = item[1]
            array_len: Optional[int] = item[2]
            if array_len is not None or field_name == "table":
                ordered[field_name] = "Any"
                if field_name in factory_values:
                    factory: Callable[[], Any] = factory_values[field_name]
                    setattr(cls, field_name, field(default_factory=factory))
                elif array_len is not None:
                    length: int = array_len
                    setattr(
                        cls,
                        field_name,
                        field(default_factory=lambda length=length: [0] * length),
                    )
                else:
                    setattr(cls, field_name, field(default_factory=list))
            elif pointer:
                ordered[field_name] = "Any"
                if field_name in factory_values:
                    setattr(
                        cls,
                        field_name,
                        field(default_factory=factory_values[field_name]),
                    )
                else:
                    setattr(
                        cls, field_name, default_values.get(field_name, None)
                    )
            else:
                ordered[field_name] = "int"
                if field_name in default_values:
                    setattr(cls, field_name, default_values[field_name])
                elif field_name == "tag" and hasattr(cls, "enum_value"):
                    setattr(cls, field_name, int(cls.enum_value))
                else:
                    setattr(cls, field_name, 0)
        # Python-only attributes declared on the class follow the struct fields.
        name: str
        for name, annotation in annotations.items():
            if name not in ordered:
                ordered[name] = annotation
        cls.__annotations__ = ordered
        return cls

    return decorate

# Idx/allocator and tag constants mirrored from host/shape C.
# Live shape objects are slots in a static 10-bit table
# (TA_SHAPE_MAX == TA_SD_SLOTS == 1024).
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

# The 10-bit shape table: 1024 slots, one shape object per used index.
# A 10-bit index names a slot, so this table is the slot store. It is not
# a shapepack. Shapepacks store lists of these indexes.
# C twins: shape_table_set, shape_table_get, shape_table_clear, and
# shape_table_foldl.
shapes: List[Optional["Shape"]] = [None] * TA_SHAPE_MAX


def shape_table_set(idx: int, shape: Optional["Shape"]) -> None:
    """Store a shape at index idx of the 10-bit shape table."""
    i: int = int(idx)
    if i < 0 or i >= int(TA_SHAPE_MAX):
        raise IndexError(f"shape index {i} out of 10-bit table")
    shapes[i] = shape


def shape_table_get(idx: int) -> Optional["Shape"]:
    """Return the shape at index idx. C twin: shape_table_get.

    Returns None if idx is outside 0..1023 or the entry is empty.
    """
    i: int = int(idx)
    if i < 0 or i >= int(TA_SHAPE_MAX):
        return None
    return shapes[i]


def shape_table_clear() -> None:
    """Empty every entry of the shape table. The table keeps 1024 entries."""
    i: int
    for i in range(int(TA_SHAPE_MAX)):
        shapes[i] = None


def shape_table_foldl(
    fun: Callable[[Any, Optional["Shape"]], Any], acc: Any
) -> Any:
    """Fold left over the shapes stored in the shape table.

    fun(acc, shape) returns the next accumulator. Empty slots are skipped.
    C twin: shape_table_foldl.
    """
    idx: int
    for idx in range(int(TA_SHAPE_MAX)):
        shape: Optional[Shape] = shape_table_get(idx)
        if shape is not None:
            acc = fun(acc, shape)
    return acc


# One global list of shape classes. The C generator reads it to write
# one switch case per shape class.
shape_classes: List[Type["Shape"]] = []


def register_shape_class(shape_cls: Type["Shape"]) -> Type["Shape"]:
    """Check that shape_cls is a subclass of Shape, then upsert it into shape_classes.

    Upsert means: if this class is already in the list, replace that entry;
    otherwise append it. Registering records a shape class for code
    generation. It creates no shape object and stores nothing in shapes.
    """
    if not isinstance(shape_cls, type) or not issubclass(shape_cls, Shape):
        raise TypeError(f"{shape_cls!r} is not a Shape subclass")
    if int(shape_cls.enum_value) == int(TA_SHAPE_TAG_NONE):
        raise ValueError(f"cannot register {shape_cls.__name__} base")
    i: int
    for i, existing in enumerate(shape_classes):
        if existing is shape_cls or existing.__name__ == shape_cls.__name__:
            shape_classes[i] = shape_cls
            return shape_cls
    shape_classes.append(shape_cls)
    return shape_cls


def registered_shape_classes(
    base: Optional[Type["Shape"]] = None,
) -> List[Type["Shape"]]:
    """Return shape classes from the one global list shape_classes.

    base selects a subset by subclass: ContentShape returns the classes
    that are subclasses of ContentShape, and XYShapeBase returns the
    classes that are subclasses of XYShapeBase. None returns every class
    in the global list. The result is ordered by enum_value and class name.
    """
    chosen: List[Type[Shape]] = []
    c: Type[Shape]
    for c in shape_classes:
        if int(c.enum_value) == int(TA_SHAPE_TAG_NONE):
            continue
        if base is None or base is Shape or issubclass(c, base):
            chosen.append(c)
    return sorted(chosen, key=lambda item: (int(item.enum_value), item.__name__))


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

    @classmethod
    def dispatch_paint_local(cls, shape: Optional["Shape"]) -> None:
        """Call paint_local on the one shape passed in.

        C twin: a switch on the shape tag, then that class's paint_local.
        Python calls the method on the shape object. ContentShape and
        XYShapeBase ignore a shape that is not an instance of that base.
        Local pixmap bake only. Nothing is written to the screen.
        The shape stays dirty.
        """
        if shape is None:
            return
        if cls is not Shape and not isinstance(shape, cls):
            return
        shape.paint_local()

    @classmethod
    def dispatch_paint_screen(
        cls,
        shape: Optional["Shape"],
        pushes: Optional[List[Tuple[int, int, int, int, int]]] = None,
    ) -> None:
        """Call paint_screen on the one shape passed in.

        C twin: a switch on the shape tag. Python calls the method on the
        shape object. Only XYShape writes the screen. A content shape's
        paint_screen does nothing.
        """
        if shape is None:
            return
        if cls is not Shape and not isinstance(shape, cls):
            return
        shape.paint_screen(pushes if pushes is not None else [])

    @classmethod
    def dispatch_clear_dirty(cls, shape: Optional["Shape"]) -> None:
        """Call clear_dirty on the one shape passed in."""
        if shape is None:
            return
        if cls is not Shape and not isinstance(shape, cls):
            return
        shape.clear_dirty()

    def any_dirty(self) -> int:
        """Return 1 if this shape is dirty, otherwise 0.

        A shape with no children reads its own dirty bit.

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
            annotate_c_docstrings(f"/* {name} -- 1:1 with Python {cls}.paint_local (leaf 2a). */\n"
            f"#ifndef {enum}\n"
            f"#define {enum} {int(type(self).enum_value)}\n"
            "#endif\n"
            "\n"
            f"void {name}(Shape *self)\n"
            "{\n"
            f"    {st} *s = ({st} *)self;\n"
            "    if (s == NULL) {\n"
            "        return;\n"
            "    }\n"
            f"    if (!{dirty_fn}(self)) {{\n"
            "        return;\n"
            "    }\n"
            "    shape_bake(self);\n"
            "}\n")
        )

    def paint_screen_c(self) -> str:
        """Stub 2b emitter: content no-op (XY overrides)."""
        name = self.c_paint_screen_name
        cls = type(self).__name__
        return (
            annotate_c_docstrings(f"/* {name} -- 1:1 with Python {cls}.paint_screen (content no-op). */\n"
            f"void {name}(Shape *self)\n"
            "{\n"
            "    (void)self;\n"
            "}\n")
        )

    def clear_dirty_c(self) -> str:
        """Stub clear-dirty emitter: leaf writes dirty = 0."""
        name = self.c_clear_dirty_name
        st = self.c_struct_name
        cls = type(self).__name__
        enum = f"{cls}_enum_value"
        return (
            annotate_c_docstrings(f"/* {name} -- 1:1 with Python {cls}.clear_dirty (leaf). */\n"
            f"#ifndef {enum}\n"
            f"#define {enum} {int(type(self).enum_value)}\n"
            "#endif\n"
            "\n"
            f"void {name}(Shape *self)\n"
            "{\n"
            f"    {st} *s = ({st} *)self;\n"
            "    if (s == NULL) {\n"
            "        return;\n"
            "    }\n"
            "    s->dirty = 0;\n"
            "}\n")
        )

    def struct_c(self) -> str:
        """Return this class's struct definition from lib/ta_shape_dispatch.h."""
        return struct_snippet(type(self).c_struct_name)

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
            annotate_c_docstrings(f"/* {name} -- 1:1 with Python {cls}.draw (stub). */\n"
            f"void {name}(Shape *self)\n"
            "{\n"
            f"    {st} *s = ({st} *)self;\n"
            "    if (s == NULL) {\n"
            "        return;\n"
            "    }\n"
            "    s->dirty = 0;\n"
            "}\n")
        )

    def dirty_c(self) -> str:
        """Stub dirty emitter: leaf reads the dirty bit, int return."""
        name = self.c_dirty_name
        st = self.c_struct_name
        cls = type(self).__name__
        enum = f"{cls}_enum_value"
        return (
            annotate_c_docstrings(f"/* {name} -- 1:1 with Python {cls}.any_dirty (leaf bit). */\n"
            f"#ifndef {enum}\n"
            f"#define {enum} {int(type(self).enum_value)}\n"
            "#endif\n"
            "\n"
            f"int {name}(Shape *self)\n"
            "{\n"
            f"    {st} *s = ({st} *)self;\n"
            "    if (s == NULL) {\n"
            "        return 0;\n"
            "    }\n"
            "    return s->dirty != 0;\n"
            "}\n")
        )


class ContentShape(Shape):
    """Local pixmap builder (BitMap, L2R, Viewport, T2B, Recolor, Swap, ...).

    Bake only (paint 2a). May nest in content composites per parent rules.
    Cannot be a paint 2b root. XYShape is not a ContentShape.
    """

    c_struct_name: ClassVar[str] = "ContentShape_struct"


class XYShapeBase(Shape):
    """Tagged base for absolute-place shapes that reach paint 2b.

    The shape class that uses this base is xy.XYShape. This base is here
    so registered_shape_classes can include the XYShape class without
    importing xy.py, which would be an import cycle.
    """

    c_struct_name: ClassVar[str] = "XYShape_struct"


def update_all(time_millis: int) -> None:
    """Call update once on each shape stored in the shape table.

    Module-level function. It takes time_millis and no shape argument.
    C twin: update_all. The loop visits table slots from index 0 through
    1023 and calls update(time_millis) on the shape in each occupied
    slot. Each shape object's own update method runs.
    """
    def visit(acc: None, shape: Optional[Shape]) -> None:
        if shape is not None:
            shape.update(time_millis)
        return acc

    shape_table_foldl(visit, None)


def draw_all() -> None:
    """Call draw once on each shape stored in the shape table.

    Module-level function. It takes no shape argument and no time_millis.
    C twin: draw_all. The loop visits table slots from index 0 through
    1023 and calls draw() on the shape in each occupied slot.
    """
    def visit(acc: None, shape: Optional[Shape]) -> None:
        if shape is not None:
            shape.draw()
        return acc

    shape_table_foldl(visit, None)


def is_dirty(shape: Optional["Shape"]) -> int:
    """Return 1 if this one shape, or a child it contains, is dirty.

    Module-level function. It takes the one shape to query.
    C twin: is_dirty. None or an unknown tag returns 0.
    This query does not change the dirty field. clear_dirty marks a
    shape clean by setting dirty to 0.
    A composite shape's any_dirty also asks whether child shapes,
    found by index in the 10-bit shape table, are dirty.
    """
    if shape is None:
        return 0
    # C returns 0 when the tag is not a known shape class. A Python shape
    # object keeps its class when a test writes a different tag, so a tag
    # that does not match the object's class is treated as unknown.
    if int(shape.tag) != int(type(shape).enum_value):
        return 0
    return int(shape.any_dirty())


def child_any_dirty(child: Optional["Shape"]) -> int:
    """Return 1 if a ContentShape child, or a shape it contains, is dirty.

    XYShape in a content child position returns 0.
    A leaf child such as BitMapShape has no children, so its dirty field
    is the whole answer and is read here directly. A composite child is
    asked through is_dirty, which also checks the shapes it contains.
    Reading a leaf's dirty field keeps a pass that queries every shape in
    the table from calling the leaf's dirty query a second time through
    its parent.
    """
    if not isinstance(child, ContentShape):
        return 0
    if type(child).any_dirty is Shape.any_dirty:
        return 1 if int(child.dirty) else 0
    return is_dirty(child)


def content_child_any_dirty(idx: int) -> int:
    """Return 1 if the ContentShape at idx, or a shape it contains, is dirty.

    XY in a content idx is 0. See child_any_dirty.
    """
    return child_any_dirty(shape_table_get(idx))


def content_child_paint_local(idx: int) -> None:
    """Paint 2a into a ContentShape slot."""
    ContentShape.dispatch_paint_local(shape_table_get(idx))


def content_child_clear_dirty(idx: int) -> None:
    """Clear dirty on a ContentShape slot after paint 2b."""
    ContentShape.dispatch_clear_dirty(shape_table_get(idx))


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
