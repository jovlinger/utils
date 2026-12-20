"""TitleCompose -- minimal application UI (TITLE Recolor nest).

Name mangling (1:1 with product glass, not a library tag):
  Python TitleCompose            <->  C TitleCompose_struct
  Python TitleRecolorNest        <->  C TA_GLASS_TITLE_RC_*
  Python TitleCompose.l2r_idx    <->  C TA_GLASS_IDX_TITLE_L2R = 905
  Python TitleCompose.vp_idx     <->  C TA_GLASS_IDX_TITLE_VP = 904
  Python TitleCompose.rc_idx     <->  C TA_GLASS_IDX_TITLE_RC = 914
  Python TitleCompose.wire       <->  C TitleCompose_wire (ta_draw_glass
                                       title nest child_idx rewrite)
  Python TitleCompose.update     <->  C TitleCompose_update
  Python TitleCompose.draw       <->  C TitleCompose_draw

Application layer: refers to library Viewport/Recolor/L2R/BitMap slots
in the 10-bit table. TitleCompose is application UI, so it has no shape
tag and no case in the generated shape switches.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, List, Optional

from ..bitmap import BitMapShape
from ..constants import TA_SHAPE_MAX
from ..l2r import TA_PACK_TAG_3x10, L2RShape, shapepack_encode
from ..pack66 import pack66_rgba
from ..recolor import RecolorShape
from ..shape import Shape, draw_all, shape_table_set, update_all
from ..viewport import ViewportMotion, ViewportShape


# Product idxs. C: ta_draw_glass.h TA_GLASS_IDX_TITLE_*.
TA_GLASS_IDX_TITLE_VP: int = 904
TA_GLASS_IDX_TITLE_L2R: int = 905
TA_GLASS_IDX_TITLE_RC: int = 914


class TitleRecolorNest:
    """Product TITLE Recolor nest. C: TA_GLASS_TITLE_RC_*."""

    OFF: int = 0  # viewport o title_l2r
    OUTSIDE: int = 1  # recolor o viewport o title_l2r
    INSIDE: int = 2  # viewport o recolor o title_l2r


def _empty_table() -> List[Optional[Shape]]:
    return [None] * TA_SHAPE_MAX


def _glyph(w: int = 2, h: int = 2) -> BitMapShape:
    ink: int = pack66_rgba(63, 63, 63, 3)
    return BitMapShape(w=w, h=h, pixels=[ink] * (w * h))


def body_fixture() -> "TitleCompose":
    """TITLE Recolor OUTSIDE over L2R of three glyphs (product analog)."""
    table: List[Optional[Shape]] = _empty_table()
    table[1] = _glyph()
    table[2] = _glyph()
    table[3] = _glyph()
    words = shapepack_encode([1, 2, 3], TA_PACK_TAG_3x10, 8)
    if words is None:
        raise RuntimeError("title body_fixture: shapepack_encode failed")
    table[TA_GLASS_IDX_TITLE_L2R] = L2RShape(
        w=18, h=12, pack=words, kernings=[1, -1, 0], n_items=3
    )
    table[TA_GLASS_IDX_TITLE_VP] = ViewportShape(
        w=312,
        h=24,
        child_idx=TA_GLASS_IDX_TITLE_L2R,
        motion=ViewportMotion.LEFT2RIGHT,
        millisperpix=140,
    )
    table[TA_GLASS_IDX_TITLE_RC] = RecolorShape(
        w=312,
        h=24,
        pixels=[0] * 4,
        child_idx=TA_GLASS_IDX_TITLE_VP,
        from_r6=0x3F,
        from_g6=0x3F,
        from_b6=0x3F,
        to_r6=0x3F,
        to_g6=0,
        to_b6=0,
    )
    return TitleCompose(
        nest=TitleRecolorNest.OUTSIDE,
        table=table,
    )


@dataclass
class TitleCompose:
    """Minimal app UI: TITLE L2R + Viewport + optional Recolor nest."""

    c_struct_name: ClassVar[str] = "TitleCompose_struct"
    c_update_name: ClassVar[str] = "TitleCompose_update"
    c_draw_name: ClassVar[str] = "TitleCompose_draw"

    nest: int = TitleRecolorNest.OFF
    l2r_idx: int = TA_GLASS_IDX_TITLE_L2R
    vp_idx: int = TA_GLASS_IDX_TITLE_VP
    rc_idx: int = TA_GLASS_IDX_TITLE_RC
    table: List[Optional[Shape]] = field(default_factory=_empty_table)

    def struct_c(self) -> str:
        """Emit TitleCompose_struct -- app compose, not a library tag."""
        return (
            "/* TitleCompose_struct -- 1:1 Python TitleCompose.\n"
            " * App UI (layer 3). Product analog: TITLE nest in ta_draw_glass.\n"
            f" * Slot idxs are 10-bit (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
            " */\n"
            "typedef struct TitleCompose_struct {\n"
            "    /* TA_GLASS_TITLE_RC_OFF/OUTSIDE/INSIDE */\n"
            "    uint8_t nest;\n"
            "    /* TA_GLASS_IDX_TITLE_L2R = 905 */\n"
            "    unsigned l2r_idx;\n"
            "    /* TA_GLASS_IDX_TITLE_VP = 904 */\n"
            "    unsigned vp_idx;\n"
            "    /* TA_GLASS_IDX_TITLE_RC = 914 */\n"
            "    unsigned rc_idx;\n"
            "    /* Shape_struct *[TA_SHAPE_MAX] */\n"
            "    void **table;\n"
            "} TitleCompose_struct;\n"
        )

    def wire(self) -> None:
        """Rewrite Viewport/Recolor child_idx for the nest (product analog)."""
        vp = self.table[self.vp_idx]
        rc = self.table[self.rc_idx]
        if not isinstance(vp, ViewportShape) or not isinstance(rc, RecolorShape):
            return
        if self.nest == TitleRecolorNest.OUTSIDE:
            vp.child_idx = self.l2r_idx
            rc.child_idx = self.vp_idx
        elif self.nest == TitleRecolorNest.INSIDE:
            rc.child_idx = self.l2r_idx
            vp.child_idx = self.rc_idx
        else:
            vp.child_idx = self.l2r_idx
            rc.child_idx = self.l2r_idx

    def _publish_table(self) -> None:
        """Store this application's table in the module-level shape table."""
        i: int
        sh: Optional[Shape]
        for i, sh in enumerate(self.table):
            shape_table_set(i, sh)

    def update(self, time_millis: int) -> None:
        """Wire nest, then update each shape in the shape table."""
        self.wire()
        self._publish_table()
        update_all(time_millis)

    def draw(self) -> None:
        """Draw each shape in the shape table. No time_millis."""
        self._publish_table()
        draw_all()

    def update_c(self) -> str:
        raise NotImplementedError("emitters_c.install_title binds update_c")

    def draw_c(self) -> str:
        raise NotImplementedError("emitters_c.install_title binds draw_c")


from .emitters_c import install_title  # noqa: E402

install_title(TitleCompose)
