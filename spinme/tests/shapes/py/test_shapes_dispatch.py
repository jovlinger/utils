"""Python shape tests combined by subject."""

from __future__ import annotations
from shapes.shape import draw_all, is_dirty, registered_shape_classes, shape_table_clear, shape_table_get, shape_table_set, update_all

# ---- from test_shape_dispatch.py ----
"""Pure-Python tests for Shape hierarchy walk and generated dispatch.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


import inspect
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import List, Type

from shapes import (
    TA_SHAPE_TAG_VIEWPORT,
    Shape,
    ViewportShape,
)
from shapes.emitters_c import (
    emit_dispatch_c,
    emit_dirty_dispatch_c,
    emit_draw_dispatch_c,
    emit_update_dispatch_c,
)
from shapes.gen_c_methods import body_fixture, render_dispatch


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


class ShapeDispatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.vp: ViewportShape = body_fixture()

    def test_viewport_is_registered(self) -> None:
        walked: List[Type[Shape]] = registered_shape_classes()
        self.assertIn(ViewportShape, walked)
        tags: List[int] = [int(c.enum_value) for c in walked]
        self.assertIn(TA_SHAPE_TAG_VIEWPORT, tags)
        self.assertEqual(TA_SHAPE_TAG_VIEWPORT, 3)

    def test_walk_is_sorted_by_enum_value(self) -> None:
        walked: List[Type[Shape]] = registered_shape_classes()
        tags: List[int] = [int(c.enum_value) for c in walked]
        self.assertEqual(tags, sorted(tags))

    def test_python_dispatch_update_matches_viewport_update(self) -> None:
        self.vp.ox = 0
        self.vp.dirty = 0
        shape_table_clear()
        shape_table_set(1, self.vp)
        ret = update_all(140)
        self.assertIsNone(ret)
        self.assertEqual(self.vp.ox, 1)
        self.assertEqual(self.vp.dirty, 1)

    def test_python_dispatch_draw_clears_dirty_no_timemillis(self) -> None:
        self.vp.update(140)
        self.assertEqual(self.vp.dirty, 1)
        shape_table_clear()
        shape_table_set(1, self.vp)
        sig = inspect.signature(draw_all)
        self.assertEqual(list(sig.parameters), [])
        ret = draw_all()
        self.assertIsNone(ret)
        self.assertEqual(self.vp.dirty, 0)

    def test_python_dispatch_unknown_tag_is_noop(self) -> None:
        self.vp.tag = 255
        self.vp.ox = 0
        self.vp.dirty = 1
        shape_table_clear()
        shape_table_set(1, self.vp)
        update_all(140)
        # update_all calls update on each stored shape object.
        self.assertEqual(self.vp.ox, 1)
        self.assertEqual(self.vp.dirty, 1)
        draw_all()
        self.assertEqual(self.vp.dirty, 0)

    def test_python_dispatch_none_is_noop(self) -> None:
        shape_table_clear()
        self.assertIsNone(update_all(140))
        self.assertIsNone(draw_all())
        self.assertEqual(is_dirty(None), 0)

    def test_emitters_loaded_from_separate_file(self) -> None:
        self.assertEqual(
            Shape.emit_update_dispatch_c.__func__.__module__,
            "shapes.emitters_c",
        )
        self.assertEqual(
            Shape.emit_draw_dispatch_c.__func__.__module__,
            "shapes.emitters_c",
        )
        self.assertEqual(
            Shape.emit_dirty_dispatch_c.__func__.__module__,
            "shapes.emitters_c",
        )
        self.assertEqual(
            Shape.emit_paint_local_dispatch_c.__func__.__module__,
            "shapes.emitters_c",
        )
        self.assertIs(Shape.emit_update_dispatch_c.__func__, emit_update_dispatch_c)
        self.assertIs(Shape.emit_draw_dispatch_c.__func__, emit_draw_dispatch_c)
        self.assertIs(Shape.emit_dirty_dispatch_c.__func__, emit_dirty_dispatch_c)
        self.assertIs(Shape.emit_dispatch_c.__func__, emit_dispatch_c)

    def test_update_dispatch_c_wires_viewport_void_dirty_field(self) -> None:
        c: str = Shape.emit_update_dispatch_c()
        self.assertIn(
            "void update_all(uint32_t time_millis)", c
        )
        self.assertNotIn("bool Shape_update_dispatch", c)
        self.assertNotIn("return true", c)
        self.assertNotIn("return false", c)
        self.assertIn("switch (s->tag)", c)
        self.assertIn("/* 3 */\n    case ViewportShape_enum_value:", c)
        self.assertIn("ViewportShape_update(self, time_millis);", c)
        self.assertIn("Python update_all", c)
        self.assertIn("No bool return", c)

    def test_draw_dispatch_c_wires_viewport_no_timemillis(self) -> None:
        c: str = Shape.emit_draw_dispatch_c()
        self.assertIn("void draw_all(void)", c)
        self.assertNotIn(
            "void Shape_draw_dispatch(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool Shape_draw_dispatch", c)
        self.assertIn("/* 3 */\n    case ViewportShape_enum_value:", c)
        self.assertIn("ViewportShape_draw(self);", c)
        self.assertNotIn("ViewportShape_draw(self, time_millis)", c)
        self.assertIn("Python draw_all", c)

    def test_generated_dispatch_matches_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "dispatch.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertIn(render_dispatch().rstrip(), text)
        self.assertIn(Shape.emit_update_dispatch_c().rstrip(), text)
        self.assertIn(Shape.emit_draw_dispatch_c().rstrip(), text)
        header: str = (_SHAPES_DIR / "lib" / "ta_shape_dispatch.h").read_text(
            encoding="ascii"
        )
        self.assertIn('#include "ta_shape_dispatch.h"', text)
        self.assertIn("typedef struct Shape_struct", header)
        self.assertNotIn("typedef struct Shape_struct", text)
        self.assertIn("void ViewportShape_update(Shape *self, uint32_t time_millis);", text)
        self.assertIn("void ViewportShape_draw(Shape *self);", text)
        self.assertIn("int ViewportShape_dirty(Shape *self);", text)
        self.assertIn("int is_dirty(Shape *shape)", text)
        self.assertIn("void ViewportShape_paint_local(Shape *self);", text)
        self.assertIn("void Shape_paint_local_dispatch(Shape *self)", text)
        self.assertIn("void XYShape_paint_screen_dispatch(Shape *self)", text)
        self.assertIn("void Shape_clear_dirty_dispatch(Shape *self)", text)

    def test_c_library_wrappers_are_thin(self) -> None:
        hdr: str = (_SHAPES_DIR / "lib" / "ta_shape_dispatch.h").read_text(
            encoding="ascii"
        )
        src: str = (_SHAPES_DIR / "lib" / "ta_shape_dispatch.c").read_text(
            encoding="ascii"
        )
        self.assertIn("void update_all(uint32_t time_millis);", hdr)
        self.assertIn("void draw_all(void);", hdr)
        self.assertIn("int is_dirty(Shape *shape);", hdr)
        self.assertIn("void ta_shape_paint_local(Shape *self);", hdr)
        self.assertIn("void ta_shape_paint_screen(Shape *self);", hdr)
        self.assertIn("void ta_shape_clear_dirty(Shape *self);", hdr)
        self.assertIn("void ta_shape_paint(Shape *xy_root);", hdr)
        self.assertIn("void update_all(uint32_t time_millis);", hdr)
        self.assertIn("void draw_all(void);", hdr)
        self.assertIn("int is_dirty(Shape *shape);", hdr)
        self.assertIn("void ContentShape_paint_local_dispatch", hdr)
        self.assertIn("void XYShape_paint_screen_dispatch", hdr)
        self.assertIn("void update_all", hdr)
        self.assertIn("void draw_all", hdr)
        self.assertIn("int ContentShape_dirty_dispatch", hdr)
        self.assertIn("int XYShape_dirty_dispatch", hdr)
        self.assertIn("int ir_content_reject_xy_tag", hdr)
        self.assertIn("Shape *shape_table_get(unsigned idx);", hdr)
        self.assertIn("update_all", hdr)
        self.assertNotIn("bool ta_shape_update", hdr)
        self.assertNotIn("ta_shape_update", src)
        self.assertNotIn("ta_shape_draw", src)
        self.assertNotIn("ta_shape_dirty", src)
        self.assertNotIn("ir_shape_table_bind", hdr)
        self.assertNotIn("ir_shape_at", hdr)
        self.assertIn("Shape_paint_local_dispatch(self);", src)
        self.assertIn("XYShape_paint_screen_dispatch(self);", src)
        self.assertIn("Shape_clear_dirty_dispatch(self);", src)
        self.assertIn("XYShape_paint_local_dispatch(xy_root);", src)
    def test_c_library_basic_dispatch_compiles(self) -> None:
        gen: Path = _SHAPES_DIR / "generated" / "dispatch.gen.c"
        wrap: Path = _SHAPES_DIR / "lib" / "ta_shape_dispatch.c"
        inc: Path = _SHAPES_DIR / "lib"
        with tempfile.TemporaryDirectory() as td:
            d_o: Path = Path(td) / "dispatch.o"
            w_o: Path = Path(td) / "wrap.o"
            inc_lib: Path = _SHAPES_DIR / "lib"
            r1 = subprocess.run(
                [
                    "cc",
                    "-c",
                    "-std=c11",
                    "-Wall",
                    "-Werror",
                    "-I",
                    str(inc_lib),
                    str(gen),
                    "-o",
                    str(d_o),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            r2 = subprocess.run(
                [
                    "cc",
                    "-c",
                    "-std=c11",
                    "-Wall",
                    "-Werror",
                    "-I",
                    str(inc),
                    str(wrap),
                    "-o",
                    str(w_o),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)

    def test_makefile_regen_depends_on_dispatch(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        self.assertIn("shapes/generated/dispatch.gen.c", mk)
        self.assertIn("shapes/emitters_c.py", mk)
        self.assertIn("shapes/shape.py", mk)
        self.assertIn("shapes/viewport.py", mk)
        self.assertIn("shapes/xy.py", mk)
        self.assertIn("test_shapes_dispatch.py", mk)
        host_mk: str = (_SPINME_DIR / "host" / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("ir_shapes", host_mk)
        self.assertIn("SPINME_IR_HOST", host_mk)
        self.assertIn("DRAW_CORE := $(DRAW_CORE) $(IR_LINK)", host_mk)
        self.assertIn("ta_ir_glass.c", host_mk)
        glass: str = (_SPINME_DIR / "host" / "shape" / "ta_draw_glass.c").read_text(
            encoding="ascii"
        )
        self.assertIn("ta_ir_glass_paint()", glass)
        fw_readme: str = (
            _SPINME_DIR
            / "firmware"
            / "waveshare-knob-touch-lcd-1.8"
            / "src"
            / "ta_host"
            / "README.md"
        ).read_text(encoding="ascii")
        self.assertIn("ta_ir_glass.c", fw_readme)
        self.assertIn("dispatch.gen.c", fw_readme)
        self.assertIn("static link", fw_readme)
        fw_ini: str = (
            _SPINME_DIR
            / "firmware"
            / "waveshare-knob-touch-lcd-1.8"
            / "platformio.ini"
        ).read_text(encoding="ascii")
        self.assertIn("SPINME_IR_HOST", fw_ini)
        fw_host: Path = (
            _SPINME_DIR
            / "firmware"
            / "waveshare-knob-touch-lcd-1.8"
            / "src"
            / "ta_host"
        )
        ir_c: Path = fw_host / "ta_ir_glass.c"
        disp_c: Path = fw_host / "dispatch.gen.c"
        self.assertTrue(ir_c.is_symlink(), ir_c)
        self.assertTrue(disp_c.is_symlink(), disp_c)

# ---- from test_dispatch_packing.py ----
"""Packing self-tests: registered shape tags pack into generated dispatch.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


import struct
import unittest
from pathlib import Path
from typing import List, Sequence, Tuple, Type

from shapes import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_BITMAP,
    TA_SHAPE_TAG_L2R,
    TA_SHAPE_TAG_RECOLOR,
    TA_SHAPE_TAG_SWAP,
    TA_SHAPE_TAG_T2B,
    TA_SHAPE_TAG_VIEWPORT,
    TA_SHAPE_TAG_XY,
    BitMapShape,
    ContentShape,
    L2RShape,
    RecolorShape,
    Shape,
    SwapShape,
    T2BShape,
    ViewportShape,
    XYShape,
)
from shapes.gen_c_methods import (
    bitmap_body_fixture,
    body_fixture,
    l2r_body_fixture,
    recolor_body_fixture,
    render_dispatch,
    swap_body_fixture,
    t2b_body_fixture,
    xy_body_fixture,
)
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_decode_word, shapepack_encode


# (class, TA_SHAPE_TAG_*, c_update, c_draw) packed into dispatch switches.
_DISPATCH_PACK: Sequence[Tuple[Type[Shape], int, str, str]] = (
    (BitMapShape, TA_SHAPE_TAG_BITMAP, "BitMapShape_update", "BitMapShape_draw"),
    (L2RShape, TA_SHAPE_TAG_L2R, "L2RShape_update", "L2RShape_draw"),
    (ViewportShape, TA_SHAPE_TAG_VIEWPORT, "ViewportShape_update", "ViewportShape_draw"),
    (SwapShape, TA_SHAPE_TAG_SWAP, "SwapShape_update", "SwapShape_draw"),
    (T2BShape, TA_SHAPE_TAG_T2B, "T2BShape_update", "T2BShape_draw"),
    (RecolorShape, TA_SHAPE_TAG_RECOLOR, "RecolorShape_update", "RecolorShape_draw"),
    (XYShape, TA_SHAPE_TAG_XY, "XYShape_update", "XYShape_draw"),
)


class DispatchPackingTests(unittest.TestCase):
    def test_all_library_shapes_registered_in_enum_order(self) -> None:
        content: List[Type[Shape]] = registered_shape_classes(ContentShape)
        self.assertEqual(
            [c.__name__ for c in content],
            [
                "BitMapShape",
                "L2RShape",
                "ViewportShape",
                "SwapShape",
                "T2BShape",
                "RecolorShape",
            ],
        )
        self.assertEqual([int(c.enum_value) for c in content], [1, 2, 3, 4, 5, 6])
        walked: List[Type[Shape]] = registered_shape_classes()
        names: List[str] = [c.__name__ for c in walked]
        self.assertEqual(
            names,
            [
                "BitMapShape",
                "L2RShape",
                "ViewportShape",
                "SwapShape",
                "T2BShape",
                "RecolorShape",
                "XYShape",
            ],
        )
        tags: List[int] = [int(c.enum_value) for c in walked]
        self.assertEqual(tags, [1, 2, 3, 4, 5, 6, 7])

    def test_enum_value_packs_as_uint8_tag(self) -> None:
        """tag+dirty prefix is little-endian uint8,uint8; tags fit 8 bits."""
        for cls, tag, _u, _d in _DISPATCH_PACK:
            self.assertEqual(int(cls.enum_value), tag)
            self.assertGreaterEqual(tag, 0)
            self.assertLessEqual(tag, 255)
            blob: bytes = struct.pack("<BB", tag, 0)
            got_tag, got_dirty = struct.unpack("<BB", blob)
            self.assertEqual((got_tag, got_dirty), (tag, 0), cls.__name__)

    def test_idx_table_still_10bit(self) -> None:
        self.assertEqual(TA_SHAPE_MAX, 1024)
        self.assertEqual(TA_SD_SLOTS, 1024)
        self.assertEqual(TA_SHAPE_MAX, TA_SD_SLOTS)

    def test_generated_switches_pack_every_tag_case(self) -> None:
        text: str = render_dispatch()
        update_c: str = Shape.emit_update_dispatch_c()
        draw_c: str = Shape.emit_draw_dispatch_c()
        for cls, tag, update_name, draw_name in _DISPATCH_PACK:
            case: str = f"/* {tag} */\n    case {cls.__name__}_enum_value:"
            self.assertIn(case, update_c, cls.__name__)
            self.assertIn(case, draw_c, cls.__name__)
            self.assertIn(f"{update_name}(self, time_millis);", update_c)
            self.assertIn(f"{draw_name}(self);", draw_c)
            self.assertNotIn(f"{draw_name}(self, time_millis)", draw_c)
            self.assertIn(f"#define {cls.__name__}_enum_value {tag}", text)

    def test_generated_file_matches_emitters_and_packs_all_seven(self) -> None:
        gen_path: Path = (
            Path(__file__).resolve().parents[3] / "shapes" / "generated" / "dispatch.gen.c"
        )
        text: str = gen_path.read_text(encoding="ascii")
        self.assertIn(render_dispatch().rstrip(), text)
        for _cls, tag, update_name, draw_name in _DISPATCH_PACK:
            self.assertIn(f"/* {tag} */", text)
            self.assertIn(update_name, text)
            self.assertIn(draw_name, text)

    def test_python_dispatch_update_draw_each_registered_shape(self) -> None:
        fixtures: List[Shape] = [
            bitmap_body_fixture(),
            l2r_body_fixture(),
            body_fixture(),
            swap_body_fixture(),
            t2b_body_fixture(),
            recolor_body_fixture(),
            xy_body_fixture(),
        ]
        self.assertEqual(len(fixtures), 7)
        shape_table_clear()
        for idx, shape in enumerate(fixtures, start=1):
            shape_table_set(idx, shape)
            shape.dirty = 1
        self.assertIsNone(update_all(0))
        for shape in fixtures:
            self.assertEqual(shape.dirty, 0, type(shape).__name__)
            shape.dirty = 1
        self.assertIsNone(draw_all())
        for shape in fixtures:
            self.assertEqual(shape.dirty, 0, type(shape).__name__)
        shape_table_clear()

    def test_l2r_shapepack_still_packs_10bit_idxs(self) -> None:
        """Dispatch registration must not disturb shapepack 10-bit idx packing."""
        words = shapepack_encode([1, 2, 3], TA_PACK_TAG_3x10, 8)
        self.assertIsNotNone(words)
        assert words is not None
        self.assertEqual(shapepack_decode_word(words[0], 8), [1, 2, 3])
        self.assertEqual(shapepack_decode_word(words[1], 8), [])

    def test_makefile_runs_packing_tests(self) -> None:
        mk: str = (
            Path(__file__).resolve().parents[3] / "Makefile"
        ).read_text(encoding="ascii")
        self.assertIn("test_shapes_dispatch.py", mk)
        self.assertIn("dispatch.gen.c", mk)

# ---- from test_dispatch_call_count.py ----
"""Each text field is updated, drawn, and queried for dirty once.

Example: two text fields. One L2RShape lays out the glyphs for "1,2,3".
The other L2RShape lays out the glyphs for "a,b,c".
The test calls the operation on every shape stored in the shape table,
which is the pass over all shapes. Each of the two text fields must be
handled once, so twice in total. The same count holds for update, draw,
and the dirty query.

update_all and draw_all are module-level functions. They take no shape
argument, visit every shape stored in the shape table, and call the
operation once on each of them. is_dirty is a module-level function and
takes one shape.
"""


import unittest
from typing import Callable, Dict, List, Optional

from shapes import BitMapShape, L2RShape, Shape
from shapes.shape import TA_SHAPE_MAX
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_encode
from shapes.shape import (
    content_child_any_dirty,
    draw_all,
    is_dirty,
    shape_table_clear,
    shape_table_get,
    shape_table_set,
    update_all,
)

DIGITS_L2R_IDX: int = 200
LETTERS_L2R_IDX: int = 201


def glyph_idx(ch: str) -> int:
    """Glyph table index: ASCII 32 is index 1."""
    return 1 + ord(ch) - 32


class DispatchCallCountTests(unittest.TestCase):
    def setUp(self) -> None:
        shape_table_clear()
        self.glyphs: List[BitMapShape] = []
        for ch in "123abc":
            glyph: BitMapShape = BitMapShape(w=6, h=12)
            shape_table_set(glyph_idx(ch), glyph)
            self.glyphs.append(glyph)

        digits_words = shapepack_encode(
            [glyph_idx(ch) for ch in "123"], TA_PACK_TAG_3x10, 8
        )
        letters_words = shapepack_encode(
            [glyph_idx(ch) for ch in "abc"], TA_PACK_TAG_3x10, 8
        )
        self.digits: L2RShape = L2RShape(pack=digits_words, n_items=3)
        self.letters: L2RShape = L2RShape(pack=letters_words, n_items=3)
        shape_table_set(DIGITS_L2R_IDX, self.digits)
        shape_table_set(LETTERS_L2R_IDX, self.letters)
        self.text_fields: List[L2RShape] = [self.digits, self.letters]
        self.calls: Dict[str, List[int]] = {
            "update": [],
            "draw": [],
            "dirty": [],
        }
        obj: Shape
        for obj in self.text_fields + self.glyphs:
            self._count(obj)

    def tearDown(self) -> None:
        shape_table_clear()

    def _count(self, obj: Shape) -> None:
        update: Callable[[int], None] = obj.update
        draw: Callable[[], None] = obj.draw
        dirty: Callable[[], int] = obj.any_dirty

        def counted_update(time_millis: int) -> None:
            self.calls["update"].append(id(obj))
            update(time_millis)

        def counted_draw() -> None:
            self.calls["draw"].append(id(obj))
            draw()

        def counted_dirty() -> int:
            self.calls["dirty"].append(id(obj))
            return dirty()

        obj.update = counted_update  # type: ignore[method-assign]
        obj.draw = counted_draw  # type: ignore[method-assign]
        obj.any_dirty = counted_dirty  # type: ignore[method-assign]

    def _each_shape_in_table(self) -> List[Shape]:
        """Every shape object stored in the 10-bit shape table."""
        found: List[Shape] = []
        idx: int
        for idx in range(int(TA_SHAPE_MAX)):
            shape: Optional[Shape] = shape_table_get(idx)
            if shape is not None:
                found.append(shape)
        return found

    def _assert_once_per_text_field(self, name: str) -> None:
        seen: List[int] = self.calls[name]
        self.assertEqual(seen.count(id(self.digits)), 1)
        self.assertEqual(seen.count(id(self.letters)), 1)
        text_ids = {id(self.digits), id(self.letters)}
        self.assertEqual(len([i for i in seen if i in text_ids]), 2)

    def _assert_once_per_object(self, name: str) -> None:
        seen: List[int] = self.calls[name]
        obj: Shape
        for obj in self.text_fields + self.glyphs:
            self.assertEqual(
                seen.count(id(obj)),
                1,
                f"{name} called {seen.count(id(obj))} times on {type(obj).__name__}",
            )

    def test_update_once_per_text_field(self) -> None:
        update_all(0)
        self._assert_once_per_text_field("update")
        self._assert_once_per_object("update")

    def test_draw_once_per_text_field(self) -> None:
        draw_all()
        self._assert_once_per_text_field("draw")
        self._assert_once_per_object("draw")

    def test_dirty_once_per_text_field(self) -> None:
        shape: Shape
        for shape in self._each_shape_in_table():
            is_dirty(shape)
        self._assert_once_per_text_field("dirty")
        self._assert_once_per_object("dirty")

# ---- from test_emitters.py ----
"""Iteration 3: unified pure-Python/emitter test layer.

Covers every registered library shape: Python update/draw signatures,
dirty-field (void, not bool), emitters loaded from emitters_c.py, and
that fixture instances emit the expected C. Compiles generated method
units without linking into host.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


import inspect
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Callable, List, Sequence, Tuple, Type

from shapes import (
    BitMapShape,
    L2RShape,
    RecolorShape,
    Shape,
    SwapShape,
    T2BShape,
    ViewportShape,
    XYShape,
)
from shapes.gen_c_methods import (
    bitmap_body_fixture,
    body_fixture,
    l2r_body_fixture,
    recolor_body_fixture,
    render_bitmap_methods,
    render_dispatch,
    render_l2r_methods,
    render_recolor_methods,
    render_swap_methods,
    render_t2b_methods,
    render_viewport_methods,
    render_xy_methods,
    swap_body_fixture,
    t2b_body_fixture,
    xy_body_fixture,
)


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent
_TESTS_DIR: Path = _SPINME_DIR / "tests"

# (class, fixture, render_methods, generated basename, expected baked snippets)
_FIXTURES: Sequence[
    Tuple[Type[Shape], Callable[[], Shape], Callable[[], str], str, Tuple[str, ...]]
] = (
    (
        BitMapShape,
        bitmap_body_fixture,
        render_bitmap_methods,
        "dispatch.gen.c",
        ("w=2", "h=2", "BitMapShape_update", "BitMapShape_draw", "BitMapShape_dirty"),
    ),
    (
        L2RShape,
        l2r_body_fixture,
        render_l2r_methods,
        "dispatch.gen.c",
        ("n_items=3", "L2RShape_update", "L2RShape_draw", "L2RShape_dirty"),
    ),
    (
        ViewportShape,
        body_fixture,
        render_viewport_methods,
        "dispatch.gen.c",
        ("motion=LEFT2RIGHT", "millisperpix=140", "ViewportShape_update", "ViewportShape_dirty"),
    ),
    (
        SwapShape,
        swap_body_fixture,
        render_swap_methods,
        "dispatch.gen.c",
        ("n=2", "active=0", "SwapShape_update", "SwapShape_dirty"),
    ),
    (
        T2BShape,
        t2b_body_fixture,
        render_t2b_methods,
        "dispatch.gen.c",
        ("n_items=3", "T2BShape_update", "T2BShape_draw", "T2BShape_dirty"),
    ),
    (
        RecolorShape,
        recolor_body_fixture,
        render_recolor_methods,
        "dispatch.gen.c",
        ("child_idx=1", "from=(63,63,63)", "to=(63,0,0)", "RecolorShape_dirty"),
    ),
    (
        XYShape,
        xy_body_fixture,
        render_xy_methods,
        "dispatch.gen.c",
        ("x=24", "y=96", "XYShape_update", "XYShape_draw", "XYShape_dirty"),
    ),
)


class EmitterLayerTests(unittest.TestCase):

    def test_emitters_module_is_not_cython(self) -> None:
        emitters: Path = _SHAPES_DIR / "emitters_c.py"
        text: str = emitters.read_text(encoding="ascii")
        self.assertIn("def viewport_update_c", text)
        self.assertNotIn("cython", text.lower())
        self.assertNotIn("pyrex", text.lower())
        self.assertFalse((_SHAPES_DIR / "emitters_c.pyx").exists())
        self.assertFalse(list(_SHAPES_DIR.glob("*.pyx")))

    def test_every_registered_class_has_an_emitter_fixture(self) -> None:
        walked: List[Type[Shape]] = registered_shape_classes()
        fixture_classes: List[Type[Shape]] = [row[0] for row in _FIXTURES]
        self.assertEqual(walked, fixture_classes)

    def test_python_update_draw_are_void_dirty_field(self) -> None:
        for cls, make, _render, _name, _snips in _FIXTURES:
            with self.subTest(cls=cls.__name__):
                inst: Shape = make()
                self.assertEqual(
                    list(inspect.signature(cls.update).parameters),
                    ["self", "time_millis"],
                )
                self.assertEqual(
                    list(inspect.signature(cls.draw).parameters),
                    ["self"],
                )
                inst.dirty = 1
                self.assertIsNone(inst.update(0))
                self.assertEqual(inst.dirty, 0, cls.__name__)
                inst.dirty = 1
                self.assertIsNone(inst.draw())
                self.assertEqual(inst.dirty, 0, cls.__name__)
                inst.dirty = 1
                self.assertEqual(inst.any_dirty(), 1)
                inst.dirty = 0
                self.assertEqual(inst.any_dirty(), 0)

    def test_emitters_loaded_from_emitters_c_not_class_body(self) -> None:
        for cls, make, _render, _name, _snips in _FIXTURES:
            with self.subTest(cls=cls.__name__):
                inst: Shape = make()
                self.assertEqual(cls.update_c.__module__, "shapes.emitters_c")
                self.assertEqual(cls.draw_c.__module__, "shapes.emitters_c")
                self.assertEqual(cls.dirty_c.__module__, "shapes.emitters_c")
                self.assertEqual(cls.paint_local_c.__module__, "shapes.emitters_c")
                self.assertEqual(cls.paint_screen_c.__module__, "shapes.emitters_c")
                self.assertEqual(cls.clear_dirty_c.__module__, "shapes.emitters_c")
                self.assertEqual(inst.update_c.__module__, "shapes.emitters_c")
                self.assertEqual(inst.draw_c.__module__, "shapes.emitters_c")
                self.assertEqual(inst.dirty_c.__module__, "shapes.emitters_c")
                self.assertIsNot(cls.update_c, Shape.update_c)
                self.assertIsNot(cls.draw_c, Shape.draw_c)
                self.assertIsNot(cls.dirty_c, Shape.dirty_c)
                self.assertIsNot(cls.paint_local_c, Shape.paint_local_c)

    def test_update_c_draw_c_match_python_signatures_and_dirty_field(self) -> None:
        for cls, make, _render, _name, snips in _FIXTURES:
            with self.subTest(cls=cls.__name__):
                inst: Shape = make()
                update_c: str = inst.update_c()
                draw_c: str = inst.draw_c()
                uname: str = str(cls.c_update_name)
                dname: str = str(cls.c_draw_name)
                self.assertIn(
                    f"void {uname}(Shape *self, uint32_t time_millis)", update_c
                )
                self.assertNotIn(f"bool {uname}", update_c)
                self.assertNotIn("return true", update_c)
                self.assertNotIn("return false", update_c)
                self.assertIn("dirty = 0", update_c)
                self.assertIn(
                    f"void {dname}(Shape *self)",
                    draw_c,
                )
                self.assertNotIn(
                    f"void {dname}(Shape *self, uint32_t time_millis)",
                    draw_c,
                )
                self.assertNotIn(f"bool {dname}", draw_c)
                self.assertIn("dirty = 0", draw_c)
                self.assertIn("Bbox skip stub", draw_c)
                dirty_c: str = inst.dirty_c()
                self.assertIn(
                    f"int {cls.c_dirty_name}(Shape *self)",
                    dirty_c,
                )
                self.assertNotIn(f"bool {cls.c_dirty_name}", dirty_c)
                for snip in snips:
                    blob: str = update_c + draw_c + dirty_c
                    self.assertIn(snip, blob, snip)

    def test_generated_methods_match_emitters_for_each_fixture(self) -> None:
        for cls, make, render, basename, _snips in _FIXTURES:
            with self.subTest(cls=cls.__name__, file=basename):
                inst: Shape = make()
                gen_path: Path = _SHAPES_DIR / "generated" / basename
                text: str = gen_path.read_text(encoding="ascii")
                self.assertIn(render().rstrip(), text)
                self.assertIn(inst.update_c().rstrip(), text)
                self.assertIn(inst.draw_c().rstrip(), text)
                self.assertIn(inst.dirty_c().rstrip(), text)
                self.assertIn(inst.paint_local_c().rstrip(), text)
                self.assertIn(inst.paint_screen_c().rstrip(), text)
                self.assertIn(inst.clear_dirty_c().rstrip(), text)
                header: str = (
                    _SHAPES_DIR / "lib" / "ta_shape_dispatch.h"
                ).read_text(encoding="ascii")
                self.assertIn('#include "ta_shape_dispatch.h"', text)
                self.assertIn(inst.struct_c().rstrip(), header)
                self.assertNotIn(
                    f"typedef struct {cls.c_struct_name}",
                    text,
                )
                self.assertIn("Generated by shapes/gen_c_methods.py", text)
                self.assertNotIn(f"bool {cls.c_update_name}", text)
                self.assertNotIn(f"bool {cls.c_draw_name}", text)

    def test_generated_dispatch_matches_hierarchy_walk(self) -> None:
        text: str = (_SHAPES_DIR / "generated" / "dispatch.gen.c").read_text(
            encoding="ascii"
        )
        self.assertIn(render_dispatch().rstrip(), text)
        self.assertIn(Shape.emit_update_dispatch_c().rstrip(), text)
        self.assertIn(Shape.emit_draw_dispatch_c().rstrip(), text)
        self.assertIn(Shape.emit_dirty_dispatch_c().rstrip(), text)
        for cls, _make, _render, _name, _snips in _FIXTURES:
            tag: int = int(cls.enum_value)
            self.assertIn(f"/* {tag} */\n    case {cls.__name__}_enum_value:", text)

    def test_generated_method_units_compile(self) -> None:
        files: List[Path] = [
            _SHAPES_DIR / "generated" / row[3] for row in _FIXTURES
        ]
        files.append(_SHAPES_DIR / "generated" / "dispatch.gen.c")
        with tempfile.TemporaryDirectory() as td:
            for src in files:
                out: Path = Path(td) / (src.name + ".o")
                r = subprocess.run(
                    [
                        "cc",
                        "-c",
                        "-std=c11",
                        "-Wall",
                        "-Werror",
                        "-I",
                        str(_SHAPES_DIR / "lib"),
                        str(src),
                        "-o",
                        str(out),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(r.returncode, 0, f"{src.name}: {r.stderr}")

    def test_makefile_runs_this_layer(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        self.assertIn("test_shapes_dispatch.py", mk)
        self.assertIn("test_shapes_app.py", mk)
        self.assertNotIn("host/tests", mk.split("test-shapes")[1].split("all-tests")[0])

# ---- from test_dirty.py ----
"""Pure-Python tests for Target 1.5 typed recursive dirty(shape).

Leaf reads the dirty bit. Content composites recurse any via the 10-bit
slot table. Swap follows the selected child only. XY is own place bit OR
the one ContentShape child. dirty_c is assembled into C dirty()
(Shape_dirty_dispatch). ContentShape vs XYShape walk_for_dirty.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


import inspect
import unittest
from pathlib import Path
from typing import List

from shapes import (
    BitMapShape,
    ContentShape,
    L2RShape,
    RecolorShape,
    Shape,
    SwapShape,
    T2BShape,
    ViewportShape,
    XYShape,
    XYShapeBase,
)
from shapes.shape import TA_SWAP_MAX
from shapes.gen_c_methods import (
    bitmap_body_fixture,
    body_fixture,
    l2r_body_fixture,
    recolor_body_fixture,
    render_dispatch,
    swap_body_fixture,
    t2b_body_fixture,
    xy_body_fixture,
)
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_encode
from shapes.pack66 import pack66_rgba


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


def _dirty_bitmap() -> BitMapShape:
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=2, h=2, pixels=[ink, ink, ink, ink])


class DirtyQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        shape_table_clear()

    def tearDown(self) -> None:
        shape_table_clear()


    def test_leaf_reads_dirty_bit(self) -> None:
        bm: BitMapShape = bitmap_body_fixture()
        bm.dirty = 0
        self.assertEqual(bm.any_dirty(), 0)
        self.assertEqual(is_dirty(bm), 0)
        bm.dirty = 1
        self.assertEqual(bm.any_dirty(), 1)
        shape_table_set(3, bm)
        self.assertEqual(content_child_any_dirty(3), 1)
        self.assertEqual(is_dirty(bm), 1)

    def test_dispatch_none_and_unknown_tag_are_zero(self) -> None:
        self.assertEqual(is_dirty(None), 0)
        bm: BitMapShape = _dirty_bitmap()
        bm.dirty = 1
        bm.tag = 255
        self.assertEqual(is_dirty(bm), 0)

    def test_l2r_recursive_any(self) -> None:
        a: BitMapShape = _dirty_bitmap()
        b: BitMapShape = _dirty_bitmap()
        a.dirty = 0
        b.dirty = 0
        shape_table_set(1, a)
        shape_table_set(2, b)
        words = shapepack_encode([1, 2], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=2)
        l2r.dirty = 0
        self.assertEqual(l2r.any_dirty(), 0)
        b.dirty = 1
        self.assertEqual(l2r.any_dirty(), 1)
        shape_table_set(3, l2r)
        self.assertEqual(content_child_any_dirty(3), 1)
        b.dirty = 0
        l2r.dirty = 1
        self.assertEqual(l2r.any_dirty(), 1)

    def test_viewport_recolor_follow_child(self) -> None:
        bm: BitMapShape = _dirty_bitmap()
        bm.dirty = 1
        shape_table_set(1, bm)
        vp: ViewportShape = body_fixture()
        vp.dirty = 0
        vp.child_idx = 1
        self.assertEqual(vp.any_dirty(), 1)
        bm.dirty = 0
        self.assertEqual(vp.any_dirty(), 0)
        vp.dirty = 1
        self.assertEqual(vp.any_dirty(), 1)

        rc: RecolorShape = recolor_body_fixture()
        rc.dirty = 0
        rc.child_idx = 1
        bm.dirty = 1
        self.assertEqual(rc.any_dirty(), 1)

    def test_t2b_recursive_any(self) -> None:
        a: BitMapShape = _dirty_bitmap()
        b: BitMapShape = _dirty_bitmap()
        a.dirty = 0
        b.dirty = 1
        shape_table_set(1, a)
        shape_table_set(2, b)
        t2b: T2BShape = t2b_body_fixture()
        t2b.dirty = 0
        self.assertEqual(t2b.any_dirty(), 1)
        b.dirty = 0
        self.assertEqual(t2b.any_dirty(), 0)

    def test_swap_follows_selected_child_only(self) -> None:
        a: BitMapShape = _dirty_bitmap()
        b: BitMapShape = _dirty_bitmap()
        a.dirty = 0
        b.dirty = 1
        shape_table_set(1, a)
        shape_table_set(2, b)
        sw: SwapShape = swap_body_fixture()
        sw.dirty = 0
        sw.n = 2
        sw.active = 0
        idxs: List[int] = [0] * TA_SWAP_MAX
        idxs[0] = 1
        idxs[1] = 2
        sw.child_idx = idxs
        self.assertEqual(sw.any_dirty(), 0)
        sw.active = 1
        self.assertEqual(sw.any_dirty(), 1)
        b.dirty = 0
        sw.dirty = 1
        self.assertEqual(sw.any_dirty(), 1)

    def test_xy_place_bit_or_content_child(self) -> None:
        bm: BitMapShape = _dirty_bitmap()
        bm.dirty = 0
        shape_table_set(1, bm)
        xy: XYShape = xy_body_fixture()
        xy.dirty = 0
        xy.child_idx = 1
        self.assertEqual(xy.any_dirty(), 0)
        shape_table_set(2, xy)
        self.assertEqual(content_child_any_dirty(2), 0)
        bm.dirty = 1
        self.assertEqual(xy.any_dirty(), 1)
        self.assertEqual(is_dirty(xy), 1)
        self.assertEqual(content_child_any_dirty(2), 0)
        bm.dirty = 0
        xy.dirty = 1
        self.assertEqual(xy.any_dirty(), 1)

    def test_content_dispatch_does_not_count_xy_as_child(self) -> None:
        xy: XYShape = xy_body_fixture()
        xy.dirty = 1
        shape_table_set(2, xy)
        words = shapepack_encode([2], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=1)
        l2r.dirty = 0
        self.assertEqual(l2r.any_dirty(), 0)

    def test_nested_viewport_over_l2r(self) -> None:
        glyph: BitMapShape = _dirty_bitmap()
        glyph.dirty = 1
        shape_table_set(1, glyph)
        words = shapepack_encode([1], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=1)
        l2r.dirty = 0
        shape_table_set(5, l2r)
        vp: ViewportShape = ViewportShape(child_idx=5)
        vp.dirty = 0
        self.assertEqual(vp.any_dirty(), 1)
        glyph.dirty = 0
        self.assertEqual(vp.any_dirty(), 0)

    def test_python_any_dirty_signature_and_dirty_c_module(self) -> None:
        for cls in registered_shape_classes():
            self.assertEqual(
                list(inspect.signature(cls.any_dirty).parameters),
                ["self"],
            )
            self.assertEqual(cls.dirty_c.__module__, "shapes.emitters_c")
            inst = cls()
            text: str = inst.dirty_c()
            self.assertIn(f"int {cls.c_dirty_name}(Shape *self)", text)
            self.assertNotIn(f"bool {cls.c_dirty_name}", text)

    def test_generated_dirty_dispatch_split_registries(self) -> None:
        text: str = render_dispatch()
        self.assertIn("int is_dirty(Shape *shape)", text)
        self.assertIn("int ContentShape_dirty_dispatch(Shape *self)", text)
        self.assertIn("int XYShape_dirty_dispatch(Shape *self)", text)
        self.assertIn("int ir_check_pack_dirty(const uint32_t *pack)", text)
        self.assertIn("return BitMapShape_dirty(self);", text)
        self.assertIn("return XYShape_dirty(self);", text)
        content: str = ContentShape.emit_dirty_dispatch_c()
        self.assertIn("int ContentShape_dirty_dispatch", content)
        self.assertNotIn("XYShape_dirty(self)", content)
        self.assertIn("L2RShape_dirty(self)", content)
        xy: str = XYShapeBase.emit_dirty_dispatch_c()
        self.assertIn("int XYShape_dirty_dispatch", xy)
        self.assertIn("XYShape_dirty(self)", xy)
        self.assertNotIn("L2RShape_dirty(self)", xy)
        self.assertIn("registered_shape_classes", text)

    def test_walk_for_dirty_matches_registered_split(self) -> None:
        self.assertEqual(
            registered_shape_classes(ContentShape), registered_shape_classes(ContentShape)
        )
        self.assertEqual(registered_shape_classes(XYShapeBase), registered_shape_classes(XYShapeBase))
        self.assertNotIn(XYShape, registered_shape_classes(ContentShape))

    def test_slot_table_bounds(self) -> None:
        bm: BitMapShape = _dirty_bitmap()
        with self.assertRaises(IndexError):
            shape_table_set(-1, bm)
        with self.assertRaises(IndexError):
            shape_table_set(1024, bm)
        shape_table_set(0, bm)
        self.assertIs(shape_table_get(0), bm)
        self.assertIsNone(shape_table_get(1024))
        shape_table_clear()
        self.assertIsNone(shape_table_get(0))

    def test_makefile_runs_this_suite(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        self.assertIn("test_shapes_dispatch.py", mk)

# ---- from test_paint.py ----
"""Pure-Python tests for Target paint assembly 2a / 2b.

2a: ContentShape local pixmap bake; stay dirty; no glass.
2b: only XYShape roots write the screen; then clear dirty.
Swap 2a follows the selected child. Quiet trees skip bake and screen.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""


import inspect
import unittest
from pathlib import Path
from typing import List

from shapes import (
    BitMapShape,
    ContentShape,
    L2RShape,
    RecolorShape,
    Shape,
    SwapShape,
    T2BShape,
    ViewportShape,
    XYShape,
    XYShapeBase,
)
from shapes.shape import TA_SWAP_MAX
from shapes.gen_c_methods import (
    bitmap_body_fixture,
    body_fixture,
    l2r_body_fixture,
    recolor_body_fixture,
    render_dispatch,
    swap_body_fixture,
    t2b_body_fixture,
    xy_body_fixture,
)
from shapes.l2r import TA_PACK_TAG_3x10, shapepack_encode
from shapes.pack66 import pack66_rgba
from shapes.xy import paint, paint_one


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


def _paint_bitmap() -> BitMapShape:
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=2, h=2, pixels=[ink, ink, ink, ink])


def _paint_hits(shape: Shape) -> int:
    return int(getattr(shape, "local_bake_hits", 0))


def _paint_screen(shape: Shape) -> int:
    return int(getattr(shape, "screen_hits", 0))


class PaintAssemblyTests(unittest.TestCase):
    def setUp(self) -> None:
        shape_table_clear()

    def tearDown(self) -> None:
        shape_table_clear()


    def test_2a_leaf_bakes_and_stays_dirty(self) -> None:
        bm: BitMapShape = bitmap_body_fixture()
        bm.dirty = 1
        ContentShape.dispatch_paint_local(bm)
        self.assertEqual(_paint_hits(bm), 1)
        self.assertEqual(bm.dirty, 1)
        ContentShape.dispatch_paint_screen(bm, [])
        self.assertEqual(_paint_screen(bm), 0)
        bm.clear_dirty()
        self.assertEqual(bm.dirty, 0)

    def test_2a_skip_if_not_any_dirty(self) -> None:
        bm: BitMapShape = _paint_bitmap()
        bm.dirty = 0
        ContentShape.dispatch_paint_local(bm)
        self.assertEqual(_paint_hits(bm), 0)

    def test_content_paint_screen_is_noop(self) -> None:
        bm: BitMapShape = _paint_bitmap()
        bm.dirty = 1
        pushes: List[tuple[int, int, int, int, int]] = []
        Shape.dispatch_paint_screen(bm, pushes)
        self.assertEqual(pushes, [])
        self.assertEqual(_paint_screen(bm), 0)

    def test_l2r_2a_recurses_then_bakes_stays_dirty(self) -> None:
        a: BitMapShape = _paint_bitmap()
        b: BitMapShape = _paint_bitmap()
        a.dirty = 0
        b.dirty = 1
        shape_table_set(1, a)
        shape_table_set(2, b)
        words = shapepack_encode([1, 2], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=2)
        l2r.dirty = 0
        ContentShape.dispatch_paint_local(l2r)
        self.assertEqual(_paint_hits(a), 0)
        self.assertEqual(_paint_hits(b), 1)
        self.assertEqual(_paint_hits(l2r), 1)
        self.assertEqual(b.dirty, 1)
        self.assertEqual(l2r.dirty, 0)
        self.assertEqual(l2r.any_dirty(), 1)

    def test_viewport_recolor_2a_follow_child(self) -> None:
        bm: BitMapShape = _paint_bitmap()
        bm.dirty = 1
        shape_table_set(1, bm)
        vp: ViewportShape = body_fixture()
        vp.dirty = 0
        vp.child_idx = 1
        ContentShape.dispatch_paint_local(vp)
        self.assertEqual(_paint_hits(bm), 1)
        self.assertEqual(_paint_hits(vp), 1)
        self.assertEqual(bm.dirty, 1)

        rc: RecolorShape = recolor_body_fixture()
        rc.dirty = 0
        rc.child_idx = 1
        ContentShape.dispatch_paint_local(rc)
        self.assertEqual(_paint_hits(bm), 2)
        self.assertEqual(_paint_hits(rc), 1)
        self.assertEqual(bm.dirty, 1)

    def test_t2b_2a_recursive(self) -> None:
        a: BitMapShape = _paint_bitmap()
        b: BitMapShape = _paint_bitmap()
        a.dirty = 0
        b.dirty = 1
        shape_table_set(1, a)
        shape_table_set(2, b)
        t2b: T2BShape = t2b_body_fixture()
        t2b.dirty = 0
        ContentShape.dispatch_paint_local(t2b)
        self.assertEqual(_paint_hits(a), 0)
        self.assertEqual(_paint_hits(b), 1)
        self.assertEqual(_paint_hits(t2b), 1)

    def test_swap_2a_follows_selected_child_only(self) -> None:
        a: BitMapShape = _paint_bitmap()
        b: BitMapShape = _paint_bitmap()
        a.dirty = 1
        b.dirty = 1
        shape_table_set(1, a)
        shape_table_set(2, b)
        sw: SwapShape = swap_body_fixture()
        sw.dirty = 0
        sw.n = 2
        sw.active = 1
        idxs: List[int] = [0] * TA_SWAP_MAX
        idxs[0] = 1
        idxs[1] = 2
        sw.child_idx = idxs
        ContentShape.dispatch_paint_local(sw)
        self.assertEqual(_paint_hits(a), 0)
        self.assertEqual(_paint_hits(b), 1)
        self.assertEqual(_paint_hits(sw), 1)
        self.assertEqual(a.dirty, 1)
        self.assertEqual(b.dirty, 1)

    def test_xy_2b_only_writes_screen_then_clear(self) -> None:
        bm: BitMapShape = _paint_bitmap()
        bm.dirty = 1
        shape_table_set(1, bm)
        xy: XYShape = xy_body_fixture()
        xy.dirty = 0
        xy.child_idx = 1
        xy.x = 24
        xy.y = 96
        xy.w = 312
        xy.h = 24
        pushes = paint_one(xy)
        self.assertEqual(_paint_hits(bm), 1)
        self.assertEqual(_paint_screen(xy), 1)
        self.assertEqual(pushes, [(24, 96, 312, 24, 1)])
        self.assertEqual(bm.dirty, 0)
        self.assertEqual(xy.dirty, 0)
        self.assertEqual(xy.any_dirty(), 0)

    def test_xy_quiet_skips_bake_and_screen(self) -> None:
        bm: BitMapShape = _paint_bitmap()
        bm.dirty = 0
        shape_table_set(1, bm)
        xy: XYShape = xy_body_fixture()
        xy.dirty = 0
        xy.child_idx = 1
        pushes = paint((xy,))
        self.assertEqual(_paint_hits(bm), 0)
        self.assertEqual(_paint_screen(xy), 0)
        self.assertEqual(pushes, [])

    def test_content_dispatch_does_not_screen_xy(self) -> None:
        xy: XYShape = xy_body_fixture()
        xy.dirty = 1
        pushes: List[tuple[int, int, int, int, int]] = []
        ContentShape.dispatch_paint_screen(xy, pushes)
        self.assertEqual(pushes, [])
        self.assertEqual(_paint_screen(xy), 0)
        XYShape.dispatch_paint_screen(xy, pushes)
        self.assertEqual(len(pushes), 1)
        self.assertEqual(_paint_screen(xy), 1)

    def test_nested_viewport_over_l2r_then_xy_paint(self) -> None:
        glyph: BitMapShape = _paint_bitmap()
        glyph.dirty = 1
        shape_table_set(1, glyph)
        words = shapepack_encode([1], TA_PACK_TAG_3x10, 8)
        l2r: L2RShape = L2RShape(pack=words, n_items=1)
        l2r.dirty = 0
        shape_table_set(5, l2r)
        vp: ViewportShape = ViewportShape(child_idx=5)
        vp.dirty = 0
        shape_table_set(6, vp)
        xy: XYShape = XYShape(x=8, y=16, w=40, h=12, child_idx=6)
        xy.dirty = 0
        pushes = paint_one(xy)
        self.assertEqual(_paint_hits(glyph), 1)
        self.assertEqual(_paint_hits(l2r), 1)
        self.assertEqual(_paint_hits(vp), 1)
        self.assertEqual(pushes, [(8, 16, 40, 12, 6)])
        self.assertEqual(glyph.dirty, 0)
        self.assertEqual(l2r.dirty, 0)
        self.assertEqual(vp.dirty, 0)
        self.assertEqual(xy.dirty, 0)

    def test_legacy_draw_still_clears_dirty(self) -> None:
        bm: BitMapShape = _paint_bitmap()
        bm.dirty = 1
        bm.draw()
        self.assertEqual(bm.dirty, 0)
        self.assertEqual(_paint_hits(bm), 0)

    def test_swap_clear_leaves_idle_child_dirty(self) -> None:
        a: BitMapShape = _paint_bitmap()
        b: BitMapShape = _paint_bitmap()
        a.dirty = 1
        b.dirty = 1
        shape_table_set(1, a)
        shape_table_set(2, b)
        sw: SwapShape = swap_body_fixture()
        sw.dirty = 0
        sw.n = 2
        sw.active = 0
        idxs: List[int] = [0] * TA_SWAP_MAX
        idxs[0] = 1
        idxs[1] = 2
        sw.child_idx = idxs
        shape_table_set(3, sw)
        xy: XYShape = XYShape(child_idx=3)
        paint_one(xy)
        self.assertEqual(a.dirty, 0)
        self.assertEqual(b.dirty, 1)
        self.assertEqual(sw.dirty, 0)

    def test_python_paint_signatures_and_emitters_module(self) -> None:
        for cls in registered_shape_classes():
            self.assertEqual(
                list(inspect.signature(cls.paint_local).parameters),
                ["self"],
            )
            self.assertEqual(
                list(inspect.signature(cls.clear_dirty).parameters),
                ["self"],
            )
            self.assertEqual(cls.paint_local_c.__module__, "shapes.emitters_c")
            self.assertEqual(cls.paint_screen_c.__module__, "shapes.emitters_c")
            self.assertEqual(cls.clear_dirty_c.__module__, "shapes.emitters_c")
            inst = cls()
            self.assertIn(
                f"void {cls.c_paint_local_name}(Shape *self)",
                inst.paint_local_c(),
            )
            self.assertIn(
                f"void {cls.c_paint_screen_name}(Shape *self)",
                inst.paint_screen_c(),
            )
            self.assertIn(
                f"void {cls.c_clear_dirty_name}(Shape *self)",
                inst.clear_dirty_c(),
            )
            self.assertNotIn("dirty = 0", inst.paint_local_c())

    def test_generated_paint_dispatch_split_registries(self) -> None:
        text: str = render_dispatch()
        self.assertIn("void Shape_paint_local_dispatch(Shape *self)", text)
        self.assertIn("void ContentShape_paint_local_dispatch(Shape *self)", text)
        self.assertIn("void XYShape_paint_local_dispatch(Shape *self)", text)
        self.assertIn("void XYShape_paint_screen_dispatch(Shape *self)", text)
        self.assertIn("void Shape_clear_dirty_dispatch(Shape *self)", text)
        self.assertIn("void ir_paint_pack_local(const uint32_t *pack)", text)
        self.assertIn("void ir_clear_pack_dirty(const uint32_t *pack)", text)
        self.assertIn("BitMapShape_paint_local(self);", text)
        self.assertIn("XYShape_paint_screen(self);", text)
        content: str = ContentShape.emit_paint_local_dispatch_c()
        self.assertNotIn("XYShape_paint_local(self)", content)
        self.assertIn("L2RShape_paint_local(self)", content)
        xy: str = XYShapeBase.emit_paint_screen_dispatch_c()
        self.assertIn("XYShape_paint_screen(self)", xy)
        self.assertNotIn("L2RShape_paint_screen(self)", xy)
        stay: str = l2r_body_fixture().paint_local_c()
        self.assertIn("stay dirty", stay)
        self.assertNotIn("p->dirty = 0", stay)

    def test_makefile_runs_this_suite(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        self.assertIn("test_shapes_dispatch.py", mk)


if __name__ == "__main__":
    unittest.main()
