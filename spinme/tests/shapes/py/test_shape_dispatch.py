"""Pure-Python tests for Shape hierarchy walk and generated dispatch.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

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
        walked: List[Type[Shape]] = Shape.walk_registered()
        self.assertIn(ViewportShape, walked)
        tags: List[int] = [int(c.enum_value) for c in walked]
        self.assertIn(TA_SHAPE_TAG_VIEWPORT, tags)
        self.assertEqual(TA_SHAPE_TAG_VIEWPORT, 3)

    def test_walk_is_sorted_by_enum_value(self) -> None:
        walked: List[Type[Shape]] = Shape.walk_registered()
        tags: List[int] = [int(c.enum_value) for c in walked]
        self.assertEqual(tags, sorted(tags))

    def test_python_dispatch_update_matches_viewport_update(self) -> None:
        self.vp.ox = 0
        self.vp.dirty = 0
        ret = Shape.dispatch_update(self.vp, 140)
        self.assertIsNone(ret)
        self.assertEqual(self.vp.ox, 1)
        self.assertEqual(self.vp.dirty, 1)

    def test_python_dispatch_draw_clears_dirty_no_timemillis(self) -> None:
        self.vp.update(140)
        self.assertEqual(self.vp.dirty, 1)
        sig = inspect.signature(Shape.dispatch_draw)
        self.assertEqual(list(sig.parameters), ["shape"])
        ret = Shape.dispatch_draw(self.vp)
        self.assertIsNone(ret)
        self.assertEqual(self.vp.dirty, 0)

    def test_python_dispatch_unknown_tag_is_noop(self) -> None:
        self.vp.tag = 255
        self.vp.ox = 0
        self.vp.dirty = 1
        Shape.dispatch_update(self.vp, 140)
        self.assertEqual(self.vp.ox, 0)
        self.assertEqual(self.vp.dirty, 1)
        Shape.dispatch_draw(self.vp)
        self.assertEqual(self.vp.dirty, 1)

    def test_python_dispatch_none_is_noop(self) -> None:
        self.assertIsNone(Shape.dispatch_update(None, 140))
        self.assertIsNone(Shape.dispatch_draw(None))
        self.assertEqual(Shape.dispatch_dirty(None), 0)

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
            "void Shape_update_dispatch(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool Shape_update_dispatch", c)
        self.assertNotIn("return true", c)
        self.assertNotIn("return false", c)
        self.assertIn("switch (s->tag)", c)
        self.assertIn("/* 3 */\n    case ViewportShape_enum_value:", c)
        self.assertIn("ViewportShape_update(self, time_millis);", c)
        self.assertIn("Python Shape.dispatch_update", c)
        self.assertIn("No bool return", c)

    def test_draw_dispatch_c_wires_viewport_no_timemillis(self) -> None:
        c: str = Shape.emit_draw_dispatch_c()
        self.assertIn("void Shape_draw_dispatch(void *self)", c)
        self.assertNotIn(
            "void Shape_draw_dispatch(void *self, uint32_t time_millis)", c
        )
        self.assertNotIn("bool Shape_draw_dispatch", c)
        self.assertIn("/* 3 */\n    case ViewportShape_enum_value:", c)
        self.assertIn("ViewportShape_draw(self);", c)
        self.assertNotIn("ViewportShape_draw(self, time_millis)", c)
        self.assertIn("Python Shape.dispatch_draw", c)

    def test_generated_dispatch_matches_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "dispatch.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_dispatch())
        self.assertIn(Shape.emit_update_dispatch_c().rstrip(), text)
        self.assertIn(Shape.emit_draw_dispatch_c().rstrip(), text)
        self.assertIn("typedef struct Shape_struct", text)
        self.assertIn("void ViewportShape_update(void *self, uint32_t time_millis);", text)
        self.assertIn("void ViewportShape_draw(void *self);", text)
        self.assertIn("int ViewportShape_dirty(void *self);", text)
        self.assertIn("int Shape_dirty_dispatch(void *self)", text)
        self.assertIn("void ViewportShape_paint_local(void *self);", text)
        self.assertIn("void Shape_paint_local_dispatch(void *self)", text)
        self.assertIn("void XYShape_paint_screen_dispatch(void *self)", text)
        self.assertIn("void Shape_clear_dirty_dispatch(void *self)", text)

    def test_c_library_wrappers_are_thin(self) -> None:
        hdr: str = (_SHAPES_DIR / "lib" / "ta_shape_dispatch.h").read_text(
            encoding="ascii"
        )
        src: str = (_SHAPES_DIR / "lib" / "ta_shape_dispatch.c").read_text(
            encoding="ascii"
        )
        self.assertIn("void ta_shape_update(void *self, uint32_t time_millis);", hdr)
        self.assertIn("void ta_shape_draw(void *self);", hdr)
        self.assertIn("int ta_shape_dirty(void *self);", hdr)
        self.assertIn("void ta_shape_paint_local(void *self);", hdr)
        self.assertIn("void ta_shape_paint_screen(void *self);", hdr)
        self.assertIn("void ta_shape_clear_dirty(void *self);", hdr)
        self.assertIn("void ta_shape_paint(void *xy_root);", hdr)
        self.assertIn("void Shape_update_dispatch(void *self, uint32_t time_millis);", hdr)
        self.assertIn("void Shape_draw_dispatch(void *self);", hdr)
        self.assertIn("int Shape_dirty_dispatch(void *self);", hdr)
        self.assertIn("void ContentShape_paint_local_dispatch", hdr)
        self.assertIn("void XYShape_paint_screen_dispatch", hdr)
        self.assertIn("void ContentShape_update_dispatch", hdr)
        self.assertIn("void XYShape_draw_dispatch", hdr)
        self.assertIn("int ContentShape_dirty_dispatch", hdr)
        self.assertIn("int XYShape_dirty_dispatch", hdr)
        self.assertIn("int ir_content_reject_xy_tag", hdr)
        self.assertIn("void *ir_shape_at(unsigned idx);", hdr)
        self.assertIn("Shape.dispatch_update", hdr)
        self.assertNotIn("bool ta_shape_update", hdr)
        self.assertIn("Shape_update_dispatch(self, time_millis);", src)
        self.assertIn("Shape_draw_dispatch(self);", src)
        self.assertIn("Shape_dirty_dispatch(self);", src)
        self.assertIn("Shape_paint_local_dispatch(self);", src)
        self.assertIn("XYShape_paint_screen_dispatch(self);", src)
        self.assertIn("Shape_clear_dirty_dispatch(self);", src)
        self.assertIn("XYShape_paint_local_dispatch(xy_root);", src)
        self.assertNotIn("time_millis", src.split("ta_shape_draw")[1].split("ta_shape_dirty")[0])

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
        self.assertIn("test_shape_dispatch.py", mk)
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

    def test_does_not_touch_host_tests(self) -> None:
        host_tests: Path = _SPINME_DIR / "host" / "tests"
        self.assertTrue(host_tests.is_dir())
        # This suite is the IR gate; frozen host tests stay out of the tree
        # this WorkItem is allowed to edit.
        self.assertNotIn("host/tests", str(Path(__file__).resolve()))


if __name__ == "__main__":
    unittest.main()
