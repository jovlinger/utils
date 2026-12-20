"""Iteration 4: minimal app UI TITLE compose (Python + emitted C).

Does not touch spinme/host/tests (frozen C/golden regression gate).
Does not register a library shape tag (ContentShape 1..6 plus XY=7).
"""

from __future__ import annotations

import inspect
import unittest
from pathlib import Path

from shapes import Shape
from shapes.app.title import (
    TA_GLASS_IDX_TITLE_L2R,
    TA_GLASS_IDX_TITLE_RC,
    TA_GLASS_IDX_TITLE_VP,
    TitleCompose,
    TitleRecolorNest,
    body_fixture,
)
from shapes.app.emitters_c import title_draw_c, title_update_c
from shapes.gen_c_methods import render_title_compose
from shapes.recolor import RecolorShape
from shapes.viewport import ViewportShape


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


class TitleComposeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app: TitleCompose = body_fixture()

    def test_does_not_live_under_host_tests(self) -> None:
        self.assertTrue((_SPINME_DIR / "host" / "tests").is_dir())
        self.assertNotIn("/host/tests/", str(Path(__file__).resolve()))

    def test_not_a_library_shape_tag(self) -> None:
        names = [c.__name__ for c in Shape.walk_registered()]
        self.assertNotIn("TitleCompose", names)
        from shapes import ContentShape

        self.assertEqual(len(ContentShape.walk_registered()), 6)
        self.assertEqual(len(names), 7)

    def test_product_idxs_are_10bit(self) -> None:
        self.assertEqual(self.app.l2r_idx, TA_GLASS_IDX_TITLE_L2R)
        self.assertEqual(self.app.vp_idx, TA_GLASS_IDX_TITLE_VP)
        self.assertEqual(self.app.rc_idx, TA_GLASS_IDX_TITLE_RC)
        self.assertEqual(TA_GLASS_IDX_TITLE_L2R, 905)
        self.assertEqual(TA_GLASS_IDX_TITLE_VP, 904)
        self.assertEqual(TA_GLASS_IDX_TITLE_RC, 914)
        for idx in (905, 904, 914):
            self.assertEqual(idx, idx & 0x3FF)

    def test_python_update_draw_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(TitleCompose.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(TitleCompose.draw).parameters),
            ["self"],
        )

    def test_emitters_from_app_emitters_file(self) -> None:
        self.assertEqual(TitleCompose.update_c.__module__, "shapes.app.emitters_c")
        self.assertEqual(TitleCompose.draw_c.__module__, "shapes.app.emitters_c")
        self.assertIs(TitleCompose.update_c, title_update_c)
        self.assertIs(TitleCompose.draw_c, title_draw_c)

    def test_wire_outside_matches_product(self) -> None:
        self.app.nest = TitleRecolorNest.OUTSIDE
        self.app.wire()
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        rc = self.app.table[TA_GLASS_IDX_TITLE_RC]
        assert isinstance(vp, ViewportShape)
        assert isinstance(rc, RecolorShape)
        self.assertEqual(vp.child_idx, TA_GLASS_IDX_TITLE_L2R)
        self.assertEqual(rc.child_idx, TA_GLASS_IDX_TITLE_VP)

    def test_wire_inside_matches_product(self) -> None:
        self.app.nest = TitleRecolorNest.INSIDE
        self.app.wire()
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        rc = self.app.table[TA_GLASS_IDX_TITLE_RC]
        assert isinstance(vp, ViewportShape)
        assert isinstance(rc, RecolorShape)
        self.assertEqual(rc.child_idx, TA_GLASS_IDX_TITLE_L2R)
        self.assertEqual(vp.child_idx, TA_GLASS_IDX_TITLE_RC)

    def test_wire_off_matches_product(self) -> None:
        self.app.nest = TitleRecolorNest.OFF
        self.app.wire()
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        rc = self.app.table[TA_GLASS_IDX_TITLE_RC]
        assert isinstance(vp, ViewportShape)
        assert isinstance(rc, RecolorShape)
        self.assertEqual(vp.child_idx, TA_GLASS_IDX_TITLE_L2R)
        self.assertEqual(rc.child_idx, TA_GLASS_IDX_TITLE_L2R)

    def test_update_scrolls_viewport_and_clears_static_dirty(self) -> None:
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        vp.ox = 0
        self.assertIsNone(self.app.update(140))
        self.assertEqual(vp.ox, 1)
        self.assertEqual(vp.dirty, 1)
        l2r = self.app.table[TA_GLASS_IDX_TITLE_L2R]
        rc = self.app.table[TA_GLASS_IDX_TITLE_RC]
        assert l2r is not None and rc is not None
        self.assertEqual(l2r.dirty, 0)
        self.assertEqual(rc.dirty, 0)

    def test_draw_clears_viewport_dirty(self) -> None:
        vp = self.app.table[TA_GLASS_IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        self.app.update(280)
        self.assertEqual(vp.dirty, 1)
        self.assertIsNone(self.app.draw())
        self.assertEqual(vp.dirty, 0)

    def test_update_c_draw_c_void_and_bakes_idxs(self) -> None:
        update_c: str = self.app.update_c()
        draw_c: str = self.app.draw_c()
        self.assertIn(
            "void TitleCompose_update(void *self, uint32_t time_millis)", update_c
        )
        self.assertNotIn("bool TitleCompose_update", update_c)
        self.assertIn("void TitleCompose_draw(void *self)", draw_c)
        self.assertNotIn(
            "void TitleCompose_draw(void *self, uint32_t time_millis)", draw_c
        )
        self.assertIn("l2r_idx=905", update_c)
        self.assertIn("vp_idx=904", update_c)
        self.assertIn("rc_idx=914", update_c)
        self.assertIn("nest=OUTSIDE", update_c)
        self.assertIn("TitleCompose_wire", update_c)
        self.assertIn("Shape_update_dispatch", update_c)
        self.assertIn("Shape_draw_dispatch", draw_c)

    def test_generated_file_matches_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "app_title_methods.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_title_compose())
        self.assertIn(self.app.update_c().rstrip(), text)
        self.assertIn(self.app.draw_c().rstrip(), text)
        self.assertIn(self.app.struct_c().rstrip(), text)

    def test_makefile_regen_includes_app_title(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        shapes_mk: str = (_SHAPES_DIR / "Makefile").read_text(encoding="ascii")
        host_mk: str = (_SPINME_DIR / "host" / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("app_title_methods.gen.c", mk)
        self.assertIn("test_app_title.py", mk)
        self.assertIn("app_title_methods.gen.c", shapes_mk)
        self.assertIn("app_title_methods.gen.c", host_mk)
        self.assertIn("app/title.py", shapes_mk)
        self.assertIn("app/emitters_c.py", shapes_mk)


if __name__ == "__main__":
    unittest.main()
