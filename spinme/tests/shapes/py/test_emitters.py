"""Iteration 3: unified pure-Python/emitter test layer.

Covers every registered library shape: Python update/draw signatures,
dirty-field (void, not bool), emitters loaded from emitters_c.py, and
that fixture instances emit the expected C. Compiles generated method
units without linking into host.

Does not touch spinme/host/tests (frozen C/golden regression gate).
"""

from __future__ import annotations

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
        "bitmap_methods.gen.c",
        ("w=2", "h=2", "BitMapShape_update", "BitMapShape_draw", "BitMapShape_dirty"),
    ),
    (
        L2RShape,
        l2r_body_fixture,
        render_l2r_methods,
        "l2r_methods.gen.c",
        ("n_items=3", "L2RShape_update", "L2RShape_draw", "L2RShape_dirty"),
    ),
    (
        ViewportShape,
        body_fixture,
        render_viewport_methods,
        "viewport_methods.gen.c",
        ("motion=LEFT2RIGHT", "millisperpix=140", "ViewportShape_update", "ViewportShape_dirty"),
    ),
    (
        SwapShape,
        swap_body_fixture,
        render_swap_methods,
        "swap_methods.gen.c",
        ("n=2", "active=0", "SwapShape_update", "SwapShape_dirty"),
    ),
    (
        T2BShape,
        t2b_body_fixture,
        render_t2b_methods,
        "t2b_methods.gen.c",
        ("n_items=3", "T2BShape_update", "T2BShape_draw", "T2BShape_dirty"),
    ),
    (
        RecolorShape,
        recolor_body_fixture,
        render_recolor_methods,
        "recolor_methods.gen.c",
        ("child_idx=1", "from=(63,63,63)", "to=(63,0,0)", "RecolorShape_dirty"),
    ),
    (
        XYShape,
        xy_body_fixture,
        render_xy_methods,
        "xy_methods.gen.c",
        ("x=24", "y=96", "XYShape_update", "XYShape_draw", "XYShape_dirty"),
    ),
)


class EmitterLayerTests(unittest.TestCase):
    def test_does_not_live_under_host_tests(self) -> None:
        self.assertTrue((_TESTS_DIR / "shapes" / "c").is_dir())
        self.assertTrue((_TESTS_DIR / "shapes" / "py").is_dir())
        here: str = str(Path(__file__).resolve())
        self.assertNotIn("/host/tests/", here)
        self.assertTrue(here.endswith("/tests/shapes/py/test_emitters.py"))

    def test_emitters_module_is_not_cython(self) -> None:
        emitters: Path = _SHAPES_DIR / "emitters_c.py"
        text: str = emitters.read_text(encoding="ascii")
        self.assertIn("def viewport_update_c", text)
        self.assertNotIn("cython", text.lower())
        self.assertNotIn("pyrex", text.lower())
        self.assertFalse((_SHAPES_DIR / "emitters_c.pyx").exists())
        self.assertFalse(list(_SHAPES_DIR.glob("*.pyx")))

    def test_every_registered_class_has_an_emitter_fixture(self) -> None:
        walked: List[Type[Shape]] = Shape.walk_registered()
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
                    f"void {uname}(void *self, uint32_t time_millis)", update_c
                )
                self.assertNotIn(f"bool {uname}", update_c)
                self.assertNotIn("return true", update_c)
                self.assertNotIn("return false", update_c)
                self.assertIn("dirty = 0", update_c)
                self.assertIn(
                    f"void {dname}(void *self)",
                    draw_c,
                )
                self.assertNotIn(
                    f"void {dname}(void *self, uint32_t time_millis)",
                    draw_c,
                )
                self.assertNotIn(f"bool {dname}", draw_c)
                self.assertIn("dirty = 0", draw_c)
                self.assertIn("Bbox skip stub", draw_c)
                dirty_c: str = inst.dirty_c()
                self.assertIn(
                    f"int {cls.c_dirty_name}(void *self)",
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
                self.assertEqual(text, render())
                self.assertIn(inst.update_c().rstrip(), text)
                self.assertIn(inst.draw_c().rstrip(), text)
                self.assertIn(inst.dirty_c().rstrip(), text)
                self.assertIn(inst.paint_local_c().rstrip(), text)
                self.assertIn(inst.paint_screen_c().rstrip(), text)
                self.assertIn(inst.clear_dirty_c().rstrip(), text)
                self.assertIn(inst.struct_c().rstrip(), text)
                self.assertIn("Generated by shapes/gen_c_methods.py", text)
                self.assertNotIn(f"bool {cls.c_update_name}", text)
                self.assertNotIn(f"bool {cls.c_draw_name}", text)

    def test_generated_dispatch_matches_hierarchy_walk(self) -> None:
        text: str = (_SHAPES_DIR / "generated" / "dispatch.gen.c").read_text(
            encoding="ascii"
        )
        self.assertEqual(text, render_dispatch())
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
        self.assertIn("test_emitters.py", mk)
        self.assertIn("test_compose.py", mk)
        self.assertNotIn("host/tests", mk.split("test-shapes")[1].split("all-tests")[0])


if __name__ == "__main__":
    unittest.main()
