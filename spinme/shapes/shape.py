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
place). Each shape class is recorded in one of two lists of shape
classes: the ContentShape list, or the XYShape list. The generator reads
those lists to write one switch case per shape class. Keeping the lists
apart means the switch for content shapes has no case for XYShape, so a
content operation cannot dispatch an XYShape as if it were an L2R child.
Shape.walk_registered returns both lists together.
ContentShape.walk_registered and XYShape.walk_registered each return
one list. The dirty switch uses the same two lists.

These lists hold shape classes used while generating C switches. They
are not lists of shape objects. Lists of shape objects, such as the
children of an L2RShape or the XYShape roots of paint, are shapepacks:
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
ContentShape vs XYShape walk_for_dirty keeps XY out of content recursion.
"""

from __future__ import annotations

import re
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

# One file defines each struct. C includes this header, and the Python
# classes below read the same definitions to create their fields.
STRUCT_HEADER: Path = Path(__file__).resolve().parent / "lib" / "ta_shape_dispatch.h"

_TYPEDEF_RE = re.compile(
    r"typedef\s+struct\s+(\w+)\s*\{(.*?)\}\s*\1\s*;",
    re.DOTALL,
)
_FIELD_RE = re.compile(
    r"^(?:const\s+)?[A-Za-z_]\w*(?:\s+[A-Za-z_]\w*)*?(?:\s+(\*+)|\s+)\s*"
    r"([A-Za-z_]\w*)\s*(?:\[\s*(\d+)\s*\])?$"
)


class StructField:
    """One field read from a typedef in STRUCT_HEADER."""

    def __init__(self, name: str, pointer: bool, array_len: Optional[int]) -> None:
        self.name: str = name
        self.pointer: bool = pointer
        self.array_len: Optional[int] = array_len


def _header_text() -> str:
    return STRUCT_HEADER.read_text(encoding="ascii")


def struct_snippet(struct_name: str) -> str:
    """Return the comment and typedef of struct_name from STRUCT_HEADER."""
    text: str = _header_text()
    match: Optional[re.Match[str]]
    for match in _TYPEDEF_RE.finditer(text):
        if match.group(1) != struct_name:
            continue
        start: int = match.start()
        before: str = text[:start].rstrip()
        if before.endswith("*/"):
            comment_start: int = before.rfind("/*")
            # Keep the comment only when it sits directly above this typedef
            # and describes this struct.
            comment: str = before[comment_start:] if comment_start >= 0 else ""
            # before ends with the closing */ of this comment, so exclude
            # those two characters when checking for an earlier comment end.
            if (
                comment_start >= 0
                and "*/" not in comment[2:-2]
                and comment.startswith(f"/* {struct_name} ")
            ):
                start = comment_start
        return text[start : match.end()] + "\n"
    raise KeyError(f"{struct_name} is not defined in {STRUCT_HEADER}")


def struct_fields(struct_name: str) -> List[StructField]:
    """Interpret the fields of struct_name from STRUCT_HEADER."""
    snippet: str = struct_snippet(struct_name)
    match: Optional[re.Match[str]] = _TYPEDEF_RE.search(snippet)
    if match is None:
        raise KeyError(struct_name)
    body: str = re.sub(r"/\*.*?\*/", "", match.group(2), flags=re.DOTALL)
    found: List[StructField] = []
    decl: str
    for decl in body.split(";"):
        decl = " ".join(decl.split())
        if not decl:
            continue
        field_match: Optional[re.Match[str]] = _FIELD_RE.match(decl)
        if field_match is None:
            raise ValueError(f"cannot read field {decl!r} in {struct_name}")
        array_len: Optional[int] = None
        if field_match.group(3) is not None:
            array_len = int(field_match.group(3))
        found.append(
            StructField(
                field_match.group(2),
                bool(field_match.group(1)),
                array_len,
            )
        )
    return found


def shared_struct(
    defaults: Optional[Mapping[str, Any]] = None,
    factories: Optional[Mapping[str, Callable[[], Any]]] = None,
) -> Callable[[Type[Any]], Type[Any]]:
    """Give a Python class the fields of its struct in STRUCT_HEADER.

    Apply this decorator under @dataclass, so dataclass builds its
    constructor from the fields read from the header. defaults and
    factories set initial values; they do not add fields. Fields already
    declared on the class that are absent from the struct stay as
    Python-only attributes.
    """
    default_values: Mapping[str, Any] = defaults or {}
    factory_values: Mapping[str, Callable[[], Any]] = factories or {}

    def decorate(cls: Type[Any]) -> Type[Any]:
        struct_name: str = cls.c_struct_name
        annotations: Dict[str, Any] = dict(getattr(cls, "__annotations__", {}))
        parsed: List[StructField] = struct_fields(struct_name)
        ordered: Dict[str, Any] = {}
        item: StructField
        for item in parsed:
            if item.array_len is not None or item.name == "table":
                ordered[item.name] = "Any"
                if item.name in factory_values:
                    factory: Callable[[], Any] = factory_values[item.name]
                    setattr(cls, item.name, field(default_factory=factory))
                elif item.array_len is not None:
                    length: int = item.array_len
                    setattr(
                        cls,
                        item.name,
                        field(default_factory=lambda length=length: [0] * length),
                    )
                else:
                    setattr(cls, item.name, field(default_factory=list))
            elif item.pointer:
                ordered[item.name] = "Any"
                if item.name in factory_values:
                    setattr(
                        cls,
                        item.name,
                        field(default_factory=factory_values[item.name]),
                    )
                else:
                    setattr(cls, item.name, default_values.get(item.name, None))
            else:
                ordered[item.name] = "int"
                if item.name in default_values:
                    setattr(cls, item.name, default_values[item.name])
                elif item.name == "tag" and hasattr(cls, "enum_value"):
                    setattr(cls, item.name, int(cls.enum_value))
                else:
                    setattr(cls, item.name, 0)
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
# Module-level storage and functions, because the table is shared by all
# shape classes. C twins: ir_shape_table_set stores the table pointer,
# ir_shape_get reads the shape at an index.
_shape_table: List[Optional["Shape"]] = [None] * TA_SHAPE_MAX


def shape_table_set(idx: int, shape: Optional["Shape"]) -> None:
    """Store a shape at index idx of the 10-bit shape table."""
    i: int = int(idx)
    if i < 0 or i >= int(TA_SHAPE_MAX):
        raise IndexError(f"shape slot {i} out of 10-bit table")
    _shape_table[i] = shape


def shape_table_get(idx: int) -> Optional["Shape"]:
    """Return the shape at index idx. C twin: ir_shape_get.

    Returns None if idx is outside 0..1023 or the slot is empty.
    """
    i: int = int(idx)
    if i < 0 or i >= int(TA_SHAPE_MAX):
        return None
    return _shape_table[i]


def shape_table_clear() -> None:
    """Empty every slot of the shape table. The table keeps 1024 slots."""
    i: int
    for i in range(int(TA_SHAPE_MAX)):
        _shape_table[i] = None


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

    @classmethod
    def register(cls, shape_cls: Type["Shape"]) -> Type["Shape"]:
        """Record one shape class so generated C switches include its case.

        shape_cls is a class such as L2RShape or XYShape. Its enum_value is
        the tag stored in the first byte of that shape's struct. Registering
        adds the class to a list that the C generator reads. For each class
        in the list, the generator writes `case <Class>_enum_value:` and a
        call to that shape class's update, draw, dirty, or paint function.

        Registering does not create a shape object and does not put anything
        into the 10-bit shape table. Shape objects live in that table and
        are named by their 10-bit index.

        ContentShape classes (BitMapShape, L2RShape, ViewportShape,
        SwapShape, T2BShape, RecolorShape) go on the ContentShape list.
        XYShape goes on the XYShape list. Shape.register sends a
        ContentShape class to ContentShape.register and rejects XYShape,
        which calls XYShape.register in xy.py.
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
        """Return the shape classes whose tags become cases in generated C.

        The result is a list of Python classes, ordered by enum_value and
        then by class name. The generator turns each class into one
        `case` of a C switch on the shape struct's tag byte. This list is
        read only while C is generated. It is not a runtime list of shape
        objects.

        Shape returns the ContentShape classes and the XYShape class.
        ContentShape returns only the content shape classes, used by the
        local-pixmap switches. XYShapeBase returns only XYShape, used by
        the paint 2b screen switch.

        Why Shape behaves differently from its subclasses: Shape is the
        base of both ContentShape and XYShapeBase, and Shape itself holds
        no list of shape classes. Each of those two subclasses holds its
        own list. ContentShape holds BitMapShape, L2RShape, ViewportShape,
        SwapShape, T2BShape, and RecolorShape. XYShapeBase holds XYShape.
        ContentShape.walk_registered and XYShapeBase.walk_registered
        therefore return the list stored on that subclass.
        Shape.walk_registered joins the two lists, because the combined
        switch Shape_update_dispatch has one case for every shape class,
        including XYShape. The content switches are generated from the
        ContentShape list alone, so they have no case for XYShape.
        Classes whose enum_value is TA_SHAPE_TAG_NONE are left out.

        Runtime lists of shape objects use shapepack words instead:
        shapepack_unpack in Python and ir_shapepack_unpack in C walk the
        bit-packed shape indexes, and stop after the word whose last
        index is 0.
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
        """Shape classes that get a case in the generated dirty switch.

        Uses the same ContentShape and XYShape class lists as update and draw.
        The dirty switch for content shapes includes only ContentShape
        classes, so it has no case that handles an XYShape as a child of
        L2R. The XYShape dirty query checks its own place bit and its one
        ContentShape child.
        """
        return cls.walk_registered()

    @classmethod
    def bind_slot(cls, idx: int, shape: Optional["Shape"]) -> None:
        """Older name for shape_table_set, kept for existing callers."""
        shape_table_set(idx, shape)

    @classmethod
    def slot_at(cls, idx: int) -> Optional["Shape"]:
        """Older name for shape_table_get, kept for existing callers."""
        return shape_table_get(idx)

    @classmethod
    def clear_slots(cls) -> None:
        """Older name for shape_table_clear, kept for existing callers."""
        shape_table_clear()

    @classmethod
    def _table_shapes(cls) -> List["Shape"]:
        """Shapes stored in the 10-bit shape table, in index order.

        Empty slots are skipped. Shape includes every stored shape.
        ContentShape includes only ContentShape objects. XYShapeBase
        includes only XYShape objects.
        """
        found: List[Shape] = []
        idx: int
        for idx in range(int(TA_SHAPE_MAX)):
            shape: Optional[Shape] = shape_table_get(idx)
            if shape is None:
                continue
            if cls is ContentShape and not isinstance(shape, ContentShape):
                continue
            if cls is XYShapeBase and not isinstance(shape, XYShapeBase):
                continue
            found.append(shape)
        return found

    @classmethod
    def dispatch_update(cls, time_millis: int) -> None:
        """Older name for update_all, kept for existing callers.

        On Shape, calls update_all. ContentShape visits only ContentShape
        objects stored in the shape table. XYShapeBase visits only
        XYShape objects stored in the shape table.
        """
        if cls is Shape:
            update_all(time_millis)
            return
        shape: Shape
        for shape in cls._table_shapes():
            shape.update(time_millis)

    @classmethod
    def dispatch_draw(cls) -> None:
        """Older name for draw_all, kept for existing callers.

        On Shape, calls draw_all. ContentShape visits only ContentShape
        objects stored in the shape table. XYShapeBase visits only
        XYShape objects stored in the shape table.
        """
        if cls is Shape:
            draw_all()
            return
        shape: Shape
        for shape in cls._table_shapes():
            shape.draw()

    @classmethod
    def dispatch_dirty(cls, shape: Optional["Shape"]) -> int:
        """Older name for the dirty query, kept for existing callers.

        On Shape, calls is_dirty(shape). ContentShape returns 0 unless
        the shape is a ContentShape. XYShapeBase returns 0 unless the
        shape is an XYShape.
        """
        if shape is None:
            return 0
        if cls is Shape:
            return is_dirty(shape)
        if cls is ContentShape and not isinstance(shape, ContentShape):
            return 0
        if cls is XYShapeBase and not isinstance(shape, XYShapeBase):
            return 0
        tag: int = int(shape.tag)
        for leaf in cls.walk_for_dirty():
            if tag == int(leaf.enum_value):
                return int(shape.any_dirty())
        return 0

    @classmethod
    def dispatch_paint_local(cls, shape: Optional["Shape"]) -> None:
        """Choose paint_local for the one shape passed in.

        C twin: ContentShape_paint_local_dispatch, paint phase 2a.
        Local pixmap bake only. Nothing is written to the screen.
        The shape stays dirty.
        ContentShape checks content shape classes. XYShapeBase bakes the one child.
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
        """Choose paint_screen for the one shape passed in.
        C twin: XYShape_paint_screen_dispatch, paint phase 2b.

        Only the XYShape class is in the screen switch. Content tags do nothing.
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

    The shape class that uses this base is xy.XYShape. This base is here
    so Shape.walk_registered can include the XYShape class without
    importing xy.py, which would be an import cycle.
    """

    _registry: ClassVar[List[Type[Shape]]] = []
    c_struct_name: ClassVar[str] = "XYShape_struct"


def _stored_shapes() -> List["Shape"]:
    """Every shape stored in the 10-bit shape table, in index order."""
    found: List[Shape] = []
    idx: int
    for idx in range(int(TA_SHAPE_MAX)):
        shape: Optional[Shape] = shape_table_get(idx)
        if shape is not None:
            found.append(shape)
    return found


def update_all(time_millis: int) -> None:
    """Call update once on each shape stored in the shape table.

    Module-level function. It takes time_millis and no shape argument.
    C twin: update_all. The loop visits table slots from index 0 through
    1023 and calls update(time_millis) on the shape in each occupied
    slot. Each shape object's own update method runs.
    """
    shape: Shape
    for shape in _stored_shapes():
        shape.update(time_millis)


def draw_all() -> None:
    """Call draw once on each shape stored in the shape table.

    Module-level function. It takes no shape argument and no time_millis.
    C twin: draw_all. The loop visits table slots from index 0 through
    1023 and calls draw() on the shape in each occupied slot.
    """
    shape: Shape
    for shape in _stored_shapes():
        shape.draw()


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
    tag: int = int(shape.tag)
    leaf: Type[Shape]
    for leaf in Shape.walk_for_dirty():
        if tag == int(leaf.enum_value):
            return int(shape.any_dirty())
    return 0


def content_child_any_dirty(idx: int) -> int:
    """Recurse into a ContentShape slot with is_dirty. XY in a content idx is 0."""
    child: Optional[Shape] = shape_table_get(idx)
    if not isinstance(child, ContentShape):
        return 0
    return is_dirty(child)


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
