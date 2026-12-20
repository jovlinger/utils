"""Application UI: FollowChrome over ContentShape + XYShape.

Does not touch spinme/host/tests (frozen C/golden regression gate).
Does not register a library shape tag (ContentShape 1..6 plus XY=7).
"""

from __future__ import annotations

import inspect
import unittest
from pathlib import Path
from typing import List, Optional, Tuple

from shapes import ContentShape, Shape, XYShape
from shapes.app.emitters_c import follow_draw_c, follow_paint_c, follow_update_c
from shapes.app.follow import (
    DEVICE_METRICS,
    EXAMPLE_METRICS,
    FollowChrome,
    TA_FOLLOW_ALBUM,
    TA_FOLLOW_ARTIST,
    TA_FOLLOW_BASE,
    TA_FOLLOW_CLOCK,
    TA_FOLLOW_DEBUG,
    TA_FOLLOW_N,
    TA_FOLLOW_NAV,
    TA_FOLLOW_TITLE,
    TA_FOLLOW_TRANSPORT,
    TA_FOLLOW_VOLUME,
    TA_FOLLOW_ZONE,
    TA_GLASS_IDX_EMPTY,
    TA_GLASS_IDX_FOLLOW_XY0,
    TA_GLASS_IDX_META_T2B,
    body_fixture,
    follow_accept_hit,
    follow_is_high_z_dynamic,
    follow_is_hole,
)
from shapes.app.title import (
    TA_GLASS_IDX_TITLE_L2R,
    TA_GLASS_IDX_TITLE_RC,
    TA_GLASS_IDX_TITLE_VP,
    TitleRecolorNest,
)
from shapes.gen_c_methods import render_follow_chrome
from shapes.t2b import T2BShape
from shapes.viewport import ViewportShape


_SHAPES_DIR: Path = Path(__file__).resolve().parents[3] / "shapes"
_SPINME_DIR: Path = _SHAPES_DIR.parent


class FollowChromeTests(unittest.TestCase):
    def setUp(self) -> None:
        Shape.clear_slots()
        self.app: FollowChrome = body_fixture()

    def tearDown(self) -> None:
        Shape.clear_slots()

    def test_does_not_live_under_host_tests(self) -> None:
        self.assertTrue((_SPINME_DIR / "host" / "tests").is_dir())
        self.assertNotIn("/host/tests/", str(Path(__file__).resolve()))

    def test_not_a_library_shape_tag(self) -> None:
        names: List[str] = [c.__name__ for c in Shape.walk_registered()]
        self.assertNotIn("FollowChrome", names)
        self.assertNotIn("TitleCompose", names)
        self.assertEqual(len(ContentShape.walk_registered()), 6)
        self.assertEqual(len(names), 7)

    def test_ten_slots_match_product(self) -> None:
        self.assertEqual(TA_FOLLOW_N, 10)
        self.assertEqual(self.app.n, 10)
        self.assertEqual(len(self.app.xy_idx), 10)
        self.assertEqual(self.app.xy_idx[0], TA_GLASS_IDX_FOLLOW_XY0)
        self.assertEqual(self.app.xy_idx[9], TA_GLASS_IDX_FOLLOW_XY0 + 9)
        for idx in self.app.xy_idx + self.app.content_idx:
            self.assertEqual(int(idx), int(idx) & 0x3FF)

    def test_holes_and_high_z_and_hits(self) -> None:
        self.assertEqual(follow_is_hole(TA_FOLLOW_ARTIST), 1)
        self.assertEqual(follow_is_hole(TA_FOLLOW_ALBUM), 1)
        self.assertEqual(follow_is_hole(TA_FOLLOW_ZONE), 0)
        self.assertEqual(follow_is_high_z_dynamic(TA_FOLLOW_TITLE), 1)
        self.assertEqual(follow_is_high_z_dynamic(TA_FOLLOW_CLOCK), 1)
        self.assertEqual(follow_is_high_z_dynamic(TA_FOLLOW_BASE), 0)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_TRANSPORT), 1)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_VOLUME), 1)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_NAV), 1)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_DEBUG), 1)
        self.assertEqual(follow_accept_hit(TA_FOLLOW_TITLE), 0)

    def test_place_matches_documented_example(self) -> None:
        self.app.place(EXAMPLE_METRICS)
        self.assertEqual(self.app.x[TA_FOLLOW_BASE], 0)
        self.assertEqual(self.app.y[TA_FOLLOW_BASE], 0)
        self.assertEqual(self.app.x[TA_FOLLOW_ZONE], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_ZONE], 40)
        self.assertEqual(self.app.x[TA_FOLLOW_ARTIST], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_ARTIST], 70)
        self.assertEqual(self.app.x[TA_FOLLOW_ALBUM], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_ALBUM], 100)
        self.assertEqual(self.app.x[TA_FOLLOW_VOLUME], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_VOLUME], 130)
        self.assertEqual(self.app.x[TA_FOLLOW_CLOCK], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_CLOCK], 166)
        self.assertEqual(self.app.x[TA_FOLLOW_NAV], 150)
        self.assertEqual(self.app.y[TA_FOLLOW_NAV], 12)
        self.assertEqual(self.app.x[TA_FOLLOW_TRANSPORT], 135)
        self.assertEqual(self.app.y[TA_FOLLOW_TRANSPORT], 135)
        self.assertEqual(self.app.x[TA_FOLLOW_TITLE], 20)
        self.assertEqual(self.app.y[TA_FOLLOW_TITLE], 168)
        self.assertEqual(self.app.x[TA_FOLLOW_DEBUG], 150)
        self.assertEqual(self.app.y[TA_FOLLOW_DEBUG], 292)

    def test_product_place_zone_holes_and_circle(self) -> None:
        self.app.product_place(EXAMPLE_METRICS)
        self.assertEqual(self.app.x[TA_FOLLOW_ZONE], 0)
        self.assertEqual(self.app.y[TA_FOLLOW_ZONE], 40)
        self.assertEqual(self.app.content_idx[TA_FOLLOW_ZONE], TA_GLASS_IDX_META_T2B)
        self.assertEqual(self.app.content_idx[TA_FOLLOW_ARTIST], TA_GLASS_IDX_EMPTY)
        self.assertEqual(self.app.content_idx[TA_FOLLOW_ALBUM], TA_GLASS_IDX_EMPTY)
        self.assertEqual(self.app.x[TA_FOLLOW_ARTIST], 0)
        self.assertEqual(self.app.y[TA_FOLLOW_ALBUM], 0)
        meta: Optional[Shape] = self.app.table[TA_GLASS_IDX_META_T2B]
        self.assertIsInstance(meta, T2BShape)
        assert isinstance(meta, T2BShape)
        vol: Optional[Shape] = self.app.table[self.app.content_idx[TA_FOLLOW_VOLUME]]
        clk: Optional[Shape] = self.app.table[self.app.content_idx[TA_FOLLOW_CLOCK]]
        vol_w: int = int(getattr(vol, "w", 0))
        clk_w: int = int(getattr(clk, "w", 0))
        edge: T2BShape = T2BShape(
            w=EXAMPLE_METRICS.panel_w,
            h=int(meta.h),
            pack=meta.pack,
            kernings=meta.kernings,
            n_items=int(meta.n_items),
            justify=meta.justify,
            radius=int(meta.radius),
            circle_cx=int(meta.circle_cx),
            circle_cy=int(meta.circle_cy),
        )
        self.assertEqual(
            self.app.x[TA_FOLLOW_VOLUME],
            edge.child_ox(0, int(self.app.y[TA_FOLLOW_VOLUME]), vol_w),
        )
        self.assertEqual(
            self.app.x[TA_FOLLOW_CLOCK],
            edge.child_ox(0, int(self.app.y[TA_FOLLOW_CLOCK]), clk_w),
        )

    def test_xy_roots_are_xyshape_over_content(self) -> None:
        roots: List[XYShape] = self.app.xy_roots()
        self.assertEqual(len(roots), TA_FOLLOW_N)
        i: int
        xy: XYShape
        for i, xy in enumerate(roots):
            self.assertIsInstance(xy, XYShape)
            child: Optional[Shape] = self.app.table[int(xy.child_idx)]
            self.assertIsInstance(child, ContentShape)
            self.assertNotIsInstance(child, XYShape)
            self.assertEqual(xy.x, self.app.x[i])
            self.assertEqual(xy.y, self.app.y[i])

    def test_title_outside_root_is_recolor(self) -> None:
        self.app.nest = TitleRecolorNest.OUTSIDE
        self.app.wire()
        self.assertEqual(self.app.title_root_idx(), TA_GLASS_IDX_TITLE_RC)
        self.assertEqual(
            self.app.content_idx[TA_FOLLOW_TITLE], TA_GLASS_IDX_TITLE_RC
        )
        title_xy: Optional[Shape] = self.app.table[
            self.app.xy_idx[TA_FOLLOW_TITLE]
        ]
        self.assertIsInstance(title_xy, XYShape)
        assert isinstance(title_xy, XYShape)
        self.assertEqual(title_xy.child_idx, TA_GLASS_IDX_TITLE_RC)

    def test_title_off_root_is_viewport(self) -> None:
        self.app.nest = TitleRecolorNest.OFF
        self.app.wire()
        self.assertEqual(self.app.title_root_idx(), TA_GLASS_IDX_TITLE_VP)
        vp: Optional[Shape] = self.app.table[TA_GLASS_IDX_TITLE_VP]
        self.assertIsInstance(vp, ViewportShape)
        assert isinstance(vp, ViewportShape)
        self.assertEqual(vp.child_idx, TA_GLASS_IDX_TITLE_L2R)

    def test_python_update_draw_paint_signatures(self) -> None:
        self.assertEqual(
            list(inspect.signature(FollowChrome.update).parameters),
            ["self", "time_millis"],
        )
        self.assertEqual(
            list(inspect.signature(FollowChrome.draw).parameters),
            ["self"],
        )
        self.assertEqual(
            list(inspect.signature(FollowChrome.paint).parameters),
            ["self", "pushes"],
        )

    def test_emitters_from_app_emitters_file(self) -> None:
        self.assertEqual(FollowChrome.update_c.__module__, "shapes.app.emitters_c")
        self.assertEqual(FollowChrome.draw_c.__module__, "shapes.app.emitters_c")
        self.assertEqual(FollowChrome.paint_c.__module__, "shapes.app.emitters_c")
        self.assertIs(FollowChrome.update_c, follow_update_c)
        self.assertIs(FollowChrome.draw_c, follow_draw_c)
        self.assertIs(FollowChrome.paint_c, follow_paint_c)

    def test_update_scrolls_title_viewport(self) -> None:
        vp: Optional[Shape] = self.app.table[TA_GLASS_IDX_TITLE_VP]
        assert isinstance(vp, ViewportShape)
        vp.ox = 0
        self.assertIsNone(self.app.update(140))
        self.assertEqual(vp.ox, 1)
        self.assertEqual(vp.dirty, 1)

    def test_paint_2b_xy_only_z_order(self) -> None:
        i: int
        for i in range(TA_FOLLOW_N):
            xy_obj: Optional[Shape] = self.app.table[self.app.xy_idx[i]]
            assert isinstance(xy_obj, XYShape)
            child: Optional[Shape] = self.app.table[int(xy_obj.child_idx)]
            if child is not None:
                child.dirty = 1
            xy_obj.dirty = 1
        pushes = self.app.paint()
        self.assertEqual(len(pushes), TA_FOLLOW_N)
        got_xy: List[Tuple[int, int]] = [(int(p[0]), int(p[1])) for p in pushes]
        want_xy: List[Tuple[int, int]] = [
            (int(self.app.x[i]), int(self.app.y[i])) for i in range(TA_FOLLOW_N)
        ]
        self.assertEqual(got_xy, want_xy)
        for i in range(TA_FOLLOW_N):
            xy_obj = self.app.table[self.app.xy_idx[i]]
            assert isinstance(xy_obj, XYShape)
            self.assertEqual(xy_obj.dirty, 0)

    def test_device_metrics_seeds_product_layout(self) -> None:
        self.app.product_place(DEVICE_METRICS)
        self.assertEqual(self.app.x[TA_FOLLOW_ZONE], 0)
        self.assertEqual(self.app.y[TA_FOLLOW_ZONE], 96)
        self.assertEqual(self.app.x[TA_FOLLOW_TITLE], 24)
        self.assertEqual(self.app.y[TA_FOLLOW_NAV], 8)

    def test_update_c_draw_c_paint_c_void_and_bakes_idxs(self) -> None:
        update_c: str = self.app.update_c()
        draw_c: str = self.app.draw_c()
        paint_c: str = self.app.paint_c()
        struct_c: str = self.app.struct_c()
        self.assertIn(
            "void FollowChrome_update(void *self, uint32_t time_millis)",
            update_c,
        )
        self.assertNotIn("bool FollowChrome_update", update_c)
        self.assertIn("void FollowChrome_draw(void *self)", draw_c)
        self.assertNotIn(
            "void FollowChrome_draw(void *self, uint32_t time_millis)", draw_c
        )
        self.assertIn("void FollowChrome_paint(void *self)", paint_c)
        self.assertIn("TitleCompose_update", update_c)
        self.assertIn("XYShape_paint_screen_dispatch", paint_c)
        self.assertIn("XYShape_paint_local_dispatch", paint_c)
        self.assertIn("XYShape_clear_dirty_dispatch", paint_c)
        self.assertIn("FollowChrome_wire_xy", update_c)
        self.assertIn("nest=OUTSIDE", update_c)
        self.assertIn("    /* TA_FOLLOW_N = 10 */\n    uint8_t n;", struct_c)
        self.assertIn(
            "    /* TA_GLASS_IDX_FOLLOW_XY0 + slot; paint 2b roots */\n"
            "    unsigned xy_idx[10];",
            struct_c,
        )
        self.assertIn("/* TA_FOLLOW_N */\n#define FollowChrome_N 10", update_c)
        self.assertNotIn("case FollowChrome", update_c)

    def test_generated_file_matches_emitters(self) -> None:
        gen_path: Path = _SHAPES_DIR / "generated" / "app_follow_methods.gen.c"
        text: str = gen_path.read_text(encoding="ascii")
        self.assertEqual(text, render_follow_chrome())
        self.assertIn(self.app.update_c().rstrip(), text)
        self.assertIn(self.app.draw_c().rstrip(), text)
        self.assertIn(self.app.paint_c().rstrip(), text)
        self.assertIn(self.app.struct_c().rstrip(), text)

    def test_makefile_regen_includes_app_follow(self) -> None:
        mk: str = (_SPINME_DIR / "Makefile").read_text(encoding="ascii")
        shapes_mk: str = (_SHAPES_DIR / "Makefile").read_text(encoding="ascii")
        host_mk: str = (_SPINME_DIR / "host" / "Makefile").read_text(
            encoding="ascii"
        )
        self.assertIn("app_follow_methods.gen.c", mk)
        self.assertIn("test_app_follow.py", mk)
        self.assertIn("app_follow_methods.gen.c", shapes_mk)
        self.assertIn("app_follow_methods.gen.c", host_mk)
        self.assertIn("app/follow.py", shapes_mk)
        self.assertIn("app/emitters_c.py", shapes_mk)
        fw_readme: str = (
            _SPINME_DIR
            / "firmware"
            / "waveshare-knob-touch-lcd-1.8"
            / "src"
            / "ta_host"
            / "README.md"
        ).read_text(encoding="ascii")
        self.assertIn("app_follow_methods.gen.c", fw_readme)


if __name__ == "__main__":
    unittest.main()
