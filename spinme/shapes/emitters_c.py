"""C emitters bound onto shape classes as update_c / draw_c / dirty_c / paint.

Class defs load this module (see viewport.py, bitmap.py, l2r.py,
recolor.py, swap.py, t2b.py, xy.py) so emitted C is not defined next to
the Python update/draw/any_dirty/paint_local bodies. Shape loads
emit_*_dispatch_c from here too. Make depends on this file to regen
shapes/generated/*.gen.c.

ContentShape vs XYShape: separate dispatch switches plus
ir_content_reject_xy_tag so generated C cannot quietly allow XY-in-L2R.
dirty_c walks registered_shape_classes(ContentShape) vs registered_shape_classes(XYShapeBase).
Paint 2a: ContentShape_paint_local_dispatch (stay dirty). Paint 2b:
XYShape_paint_screen_dispatch. Then Shape_clear_dirty_dispatch.

C comment style: put /* ... */ on its own line immediately ahead of the
statement or declarator it documents (never trailing on the same line).
"""

from __future__ import annotations
from .c_docstrings import annotate_c_docstrings

from typing import Any, Type

from .shape import TA_SHAPE_MAX, TA_SHAPE_TAG_XY, registered_shape_classes


def _motion_name(motion: int) -> str:
    from .viewport import ViewportMotion

    if motion == ViewportMotion.LEFT2RIGHT:
        return "LEFT2RIGHT"
    return str(motion)


def viewport_update_c(self: Any) -> str:
    """Emit ViewportShape_update -- 1:1 with Python ViewportShape.update.

    Signature matches def update(self, time_millis): void, self first,
    time_millis second. Dirty is a field: cleared on entry, set if ox
    changed. Does not return bool / did-update.
    """
    motion_name = _motion_name(self.motion)
    return (
        annotate_c_docstrings("/* ViewportShape_update -- 1:1 with Python ViewportShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: motion={motion_name} millisperpix={self.millisperpix}.\n"
        " * Product analog (ta_ws_ui.c update_title_scroll):\n"
        " *   ox = ((now_ms / scroll_ms) * step) % (content_w + GAP)\n"
        " * millisperpix stands in for scroll_ms/step (ms per 1px).\n"
        " * Window w stands in for period until content_w lives on the struct.\n"
        " * Dirty: cleared on entry, set if ox changed. No bool return.\n"
        " */\n"
        "/* TA_SHAPE_TAG_VIEWPORT; Class.enum_value */\n"
        "#define ViewportShape_enum_value 3\n"
        "enum {\n"
        "    VIEWPORT_MOTION_NONE = 0,\n"
        "    VIEWPORT_MOTION_LEFT2RIGHT = 1\n"
        "};\n"
        "\n"
        "void ViewportShape_update(Shape *self, uint32_t time_millis)\n"
        "{\n"
        "    ViewportShape_struct *vp;\n"
        "    uint32_t millisperpix;\n"
        "    uint32_t period;\n"
        "    int16_t ox_new;\n"
        "\n"
        "    vp = (ViewportShape_struct *)self;\n"
        "    if (vp == NULL || vp->tag != ViewportShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    vp->dirty = 0;\n"
        "    /* Field read: motion. This instance motion="
        f"{motion_name}. */\n"
        "    if (vp->motion != VIEWPORT_MOTION_LEFT2RIGHT) {\n"
        "        return;\n"
        "    }\n"
        "    /* Field read: millisperpix. This instance millisperpix="
        f"{self.millisperpix}. */\n"
        "    millisperpix = vp->millisperpix;\n"
        "    if (millisperpix == 0u) {\n"
        "        return;\n"
        "    }\n"
        "    /* Field read: w (window). Product period is content_w + GAP. */\n"
        "    period = (vp->w == 0u) ? 1u : (uint32_t)vp->w;\n"
        "    ox_new = (int16_t)((time_millis / millisperpix) % period);\n"
        "    if (ox_new == vp->ox) {\n"
        "        /* same now => quiet, like did_title=0 */\n"
        "        return;\n"
        "    }\n"
        "    vp->ox = ox_new;\n"
        "    vp->dirty = 1;\n"
        "}\n")
    )


def viewport_draw_c(self: Any) -> str:
    """Emit ViewportShape_draw -- 1:1 with Python ViewportShape.draw.

    No time_millis. Bbox/higher-Z skip is a stub. Clears dirty at end.
    """
    return (
        annotate_c_docstrings("/* ViewportShape_draw -- 1:1 with Python ViewportShape.draw.\n"
        " * No time_millis. Full bake twin remains C ta_viewport_bake.\n"
        " * Bbox skip stub: if this shape bbox and overlapping higher-Z\n"
        " * bboxes are not dirty, skip redraw. Not implemented.\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef ViewportShape_enum_value\n"
        "/* TA_SHAPE_TAG_VIEWPORT; Class.enum_value */\n"
        "#define ViewportShape_enum_value 3\n"
        "#endif\n"
        "\n"
        "void ViewportShape_draw(Shape *self)\n"
        "{\n"
        "    ViewportShape_struct *vp;\n"
        "\n"
        "    vp = (ViewportShape_struct *)self;\n"
        "    if (vp == NULL || vp->tag != ViewportShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    vp->dirty = 0;\n"
        "}\n")
    )


def viewport_dirty_c(self: Any) -> str:
    """Emit ViewportShape_dirty -- 1:1 with Python ViewportShape.any_dirty."""
    return annotate_c_docstrings(_one_child_dirty_c(self, kind="Viewport"))


def viewport_paint_local_c(self: Any) -> str:
    return annotate_c_docstrings(_one_child_paint_local_c(self, kind="Viewport"))


def viewport_paint_screen_c(self: Any) -> str:
    return annotate_c_docstrings(_content_paint_screen_c(self))


def viewport_clear_dirty_c(self: Any) -> str:
    return annotate_c_docstrings(_one_child_clear_dirty_c(self, kind="Viewport"))


def install_viewport(cls: Type[Any]) -> None:
    """Bind C emitters onto ViewportShape as update_c / draw_c / dirty_c / paint."""
    cls.update_c = viewport_update_c
    cls.draw_c = viewport_draw_c
    cls.dirty_c = viewport_dirty_c
    cls.paint_local_c = viewport_paint_local_c
    cls.paint_screen_c = viewport_paint_screen_c
    cls.clear_dirty_c = viewport_clear_dirty_c


def bitmap_update_c(self: Any) -> str:
    """Emit BitMapShape_update -- 1:1 with Python BitMapShape.update.

    Static bitmap: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        annotate_c_docstrings("/* BitMapShape_update -- 1:1 with Python BitMapShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h}.\n"
        " * Static pixmap: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " * ContentShape leaf: not a paint 2b root.\n"
        " */\n"
        "/* TA_SHAPE_TAG_BITMAP; Class.enum_value */\n"
        "#define BitMapShape_enum_value 1\n"
        "\n"
        "void BitMapShape_update(Shape *self, uint32_t time_millis)\n"
        "{\n"
        "    BitMapShape_struct *bm;\n"
        "\n"
        "    (void)time_millis;\n"
        "    bm = (BitMapShape_struct *)self;\n"
        "    if (bm == NULL || bm->tag != BitMapShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    bm->dirty = 0;\n"
        "}\n")
    )


def bitmap_draw_c(self: Any) -> str:
    """Emit BitMapShape_draw -- 1:1 with Python BitMapShape.draw."""
    return (
        annotate_c_docstrings("/* BitMapShape_draw -- 1:1 with Python BitMapShape.draw.\n"
        " * No time_millis. Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef BitMapShape_enum_value\n"
        "/* TA_SHAPE_TAG_BITMAP; Class.enum_value */\n"
        "#define BitMapShape_enum_value 1\n"
        "#endif\n"
        "\n"
        "void BitMapShape_draw(Shape *self)\n"
        "{\n"
        "    BitMapShape_struct *bm;\n"
        "\n"
        "    bm = (BitMapShape_struct *)self;\n"
        "    if (bm == NULL || bm->tag != BitMapShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    bm->dirty = 0;\n"
        "}\n")
    )


def bitmap_dirty_c(self: Any) -> str:
    """Emit BitMapShape_dirty -- 1:1 with Python BitMapShape.any_dirty."""
    return annotate_c_docstrings(_leaf_dirty_c(self))


def bitmap_paint_local_c(self: Any) -> str:
    return annotate_c_docstrings(_leaf_paint_local_c(self))


def bitmap_paint_screen_c(self: Any) -> str:
    return annotate_c_docstrings(_content_paint_screen_c(self))


def bitmap_clear_dirty_c(self: Any) -> str:
    return annotate_c_docstrings(_leaf_clear_dirty_c(self))


def install_bitmap(cls: Type[Any]) -> None:
    """Bind C emitters onto BitMapShape as update_c / draw_c / dirty_c / paint."""
    cls.update_c = bitmap_update_c
    cls.draw_c = bitmap_draw_c
    cls.dirty_c = bitmap_dirty_c
    cls.paint_local_c = bitmap_paint_local_c
    cls.paint_screen_c = bitmap_paint_screen_c
    cls.clear_dirty_c = bitmap_clear_dirty_c


def l2r_update_c(self: Any) -> str:
    """Emit L2RShape_update -- 1:1 with Python L2RShape.update.

    Static row: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        annotate_c_docstrings("/* L2RShape_update -- 1:1 with Python L2RShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h} n_items={self.n_items}.\n"
        " * Static child row: no time-driven field changes.\n"
        " * Pack idxs are ContentShape only; call ir_content_reject_xy_tag\n"
        " * (assert) if a packed child tag is TA_SHAPE_TAG_XY.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "/* TA_SHAPE_TAG_L2R; Class.enum_value */\n"
        "#define L2RShape_enum_value 2\n"
        "\n"
        "void L2RShape_update(Shape *self, uint32_t time_millis)\n"
        "{\n"
        "    L2RShape_struct *l2r;\n"
        "\n"
        "    (void)time_millis;\n"
        "    l2r = (L2RShape_struct *)self;\n"
        "    if (l2r == NULL || l2r->tag != L2RShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    l2r->dirty = 0;\n"
        "}\n")
    )


def l2r_draw_c(self: Any) -> str:
    """Emit L2RShape_draw -- 1:1 with Python L2RShape.draw."""
    return (
        annotate_c_docstrings("/* L2RShape_draw -- 1:1 with Python L2RShape.draw.\n"
        " * No time_millis. Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef L2RShape_enum_value\n"
        "/* TA_SHAPE_TAG_L2R; Class.enum_value */\n"
        "#define L2RShape_enum_value 2\n"
        "#endif\n"
        "\n"
        "void L2RShape_draw(Shape *self)\n"
        "{\n"
        "    L2RShape_struct *l2r;\n"
        "\n"
        "    l2r = (L2RShape_struct *)self;\n"
        "    if (l2r == NULL || l2r->tag != L2RShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    l2r->dirty = 0;\n"
        "}\n")
    )


def l2r_dirty_c(self: Any) -> str:
    """Emit L2RShape_dirty -- 1:1 with Python L2RShape.any_dirty."""
    return annotate_c_docstrings(_pack_dirty_c(self, kind="L2R"))


def l2r_paint_local_c(self: Any) -> str:
    return annotate_c_docstrings(_pack_paint_local_c(self, kind="L2R"))


def l2r_paint_screen_c(self: Any) -> str:
    return annotate_c_docstrings(_content_paint_screen_c(self))


def l2r_clear_dirty_c(self: Any) -> str:
    return annotate_c_docstrings(_pack_clear_dirty_c(self, kind="L2R"))


def install_l2r(cls: Type[Any]) -> None:
    """Bind C emitters onto L2RShape as update_c / draw_c / dirty_c / paint."""
    cls.update_c = l2r_update_c
    cls.draw_c = l2r_draw_c
    cls.dirty_c = l2r_dirty_c
    cls.paint_local_c = l2r_paint_local_c
    cls.paint_screen_c = l2r_paint_screen_c
    cls.clear_dirty_c = l2r_clear_dirty_c


def recolor_update_c(self: Any) -> str:
    """Emit RecolorShape_update -- 1:1 with Python RecolorShape.update.

    Static remap: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        annotate_c_docstrings("/* RecolorShape_update -- 1:1 with Python RecolorShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h} child_idx={self.child_idx}\n"
        f" * from=({self.from_r6},{self.from_g6},{self.from_b6})"
        f" to=({self.to_r6},{self.to_g6},{self.to_b6}).\n"
        " * Static from/to remap: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "/* TA_SHAPE_TAG_RECOLOR; Class.enum_value */\n"
        "#define RecolorShape_enum_value 6\n"
        "\n"
        "void RecolorShape_update(Shape *self, uint32_t time_millis)\n"
        "{\n"
        "    RecolorShape_struct *rc;\n"
        "\n"
        "    (void)time_millis;\n"
        "    rc = (RecolorShape_struct *)self;\n"
        "    if (rc == NULL || rc->tag != RecolorShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    rc->dirty = 0;\n"
        "}\n")
    )


def recolor_draw_c(self: Any) -> str:
    """Emit RecolorShape_draw -- 1:1 with Python RecolorShape.draw."""
    return (
        annotate_c_docstrings("/* RecolorShape_draw -- 1:1 with Python RecolorShape.draw.\n"
        " * No time_millis. Full bake twin remains C ta_shape_recolor_bake.\n"
        " * Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef RecolorShape_enum_value\n"
        "/* TA_SHAPE_TAG_RECOLOR; Class.enum_value */\n"
        "#define RecolorShape_enum_value 6\n"
        "#endif\n"
        "\n"
        "void RecolorShape_draw(Shape *self)\n"
        "{\n"
        "    RecolorShape_struct *rc;\n"
        "\n"
        "    rc = (RecolorShape_struct *)self;\n"
        "    if (rc == NULL || rc->tag != RecolorShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    rc->dirty = 0;\n"
        "}\n")
    )


def recolor_dirty_c(self: Any) -> str:
    """Emit RecolorShape_dirty -- 1:1 with Python RecolorShape.any_dirty."""
    return annotate_c_docstrings(_one_child_dirty_c(self, kind="Recolor"))


def recolor_paint_local_c(self: Any) -> str:
    return annotate_c_docstrings(_one_child_paint_local_c(self, kind="Recolor"))


def recolor_paint_screen_c(self: Any) -> str:
    return annotate_c_docstrings(_content_paint_screen_c(self))


def recolor_clear_dirty_c(self: Any) -> str:
    return annotate_c_docstrings(_one_child_clear_dirty_c(self, kind="Recolor"))


def install_recolor(cls: Type[Any]) -> None:
    """Bind C emitters onto RecolorShape as update_c / draw_c / dirty_c / paint."""
    cls.update_c = recolor_update_c
    cls.draw_c = recolor_draw_c
    cls.dirty_c = recolor_dirty_c
    cls.paint_local_c = recolor_paint_local_c
    cls.paint_screen_c = recolor_paint_screen_c
    cls.clear_dirty_c = recolor_clear_dirty_c


def swap_update_c(self: Any) -> str:
    """Emit SwapShape_update -- 1:1 with Python SwapShape.update.

    Static swap: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        annotate_c_docstrings("/* SwapShape_update -- 1:1 with Python SwapShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h} n={self.n} "
        f"active={self.active}.\n"
        " * Static active index: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "/* TA_SHAPE_TAG_SWAP; Class.enum_value */\n"
        "#define SwapShape_enum_value 4\n"
        "\n"
        "void SwapShape_update(Shape *self, uint32_t time_millis)\n"
        "{\n"
        "    SwapShape_struct *sw;\n"
        "\n"
        "    (void)time_millis;\n"
        "    sw = (SwapShape_struct *)self;\n"
        "    if (sw == NULL || sw->tag != SwapShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    sw->dirty = 0;\n"
        "}\n")
    )


def swap_draw_c(self: Any) -> str:
    """Emit SwapShape_draw -- 1:1 with Python SwapShape.draw."""
    return (
        annotate_c_docstrings("/* SwapShape_draw -- 1:1 with Python SwapShape.draw.\n"
        " * No time_millis. Bind twin remains C ta_shape_swap_bind.\n"
        " * Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef SwapShape_enum_value\n"
        "/* TA_SHAPE_TAG_SWAP; Class.enum_value */\n"
        "#define SwapShape_enum_value 4\n"
        "#endif\n"
        "\n"
        "void SwapShape_draw(Shape *self)\n"
        "{\n"
        "    SwapShape_struct *sw;\n"
        "\n"
        "    sw = (SwapShape_struct *)self;\n"
        "    if (sw == NULL || sw->tag != SwapShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    sw->dirty = 0;\n"
        "}\n")
    )


def swap_dirty_c(self: Any) -> str:
    """Emit SwapShape_dirty -- 1:1 with Python SwapShape.any_dirty.

    Follows the selected child only (not recursive any over idle children).
    """
    name: str = type(self).__name__
    fn: str = str(self.c_dirty_name)
    st: str = str(self.c_struct_name)
    enum: str = f"{name}_enum_value"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.any_dirty.\n"
        " * Target 1.5: Swap follows the selected child, not any.\n"
        " * Recurses via ContentShape_dirty_dispatch (registered_shape_classes).\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"int {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *sw;\n"
        "\n"
        f"    sw = ({st} *)self;\n"
        f"    if (sw == NULL || sw->tag != {enum}) {{\n"
        "        return 0;\n"
        "    }\n"
        "    if (sw->dirty != 0) {\n"
        "        return 1;\n"
        "    }\n"
        "    if (sw->n == 0u || sw->active >= sw->n) {\n"
        "        return 0;\n"
        "    }\n"
        "    {\n"
        "        Shape *child = shape_table_get(sw->child_idx[sw->active]);\n"
        "        if (child == NULL || child->header.tag == 7u) {\n"
        "            return 0;\n"
        "        }\n"
        "        /* Leaf child: read its dirty field, as Python child_any_dirty does. */\n"
        "        if (child->header.tag == BitMapShape_enum_value) {\n"
        "            return child->header.dirty != 0;\n"
        "        }\n"
        "        return ContentShape_dirty_dispatch(child);\n"
        "    }\n"
        "}\n")
    )


def swap_paint_local_c(self: Any) -> str:
    return annotate_c_docstrings(_swap_paint_local_c(self))


def swap_paint_screen_c(self: Any) -> str:
    return annotate_c_docstrings(_content_paint_screen_c(self))


def swap_clear_dirty_c(self: Any) -> str:
    return annotate_c_docstrings(_swap_clear_dirty_c(self))


def install_swap(cls: Type[Any]) -> None:
    """Bind C emitters onto SwapShape as update_c / draw_c / dirty_c / paint."""
    cls.update_c = swap_update_c
    cls.draw_c = swap_draw_c
    cls.dirty_c = swap_dirty_c
    cls.paint_local_c = swap_paint_local_c
    cls.paint_screen_c = swap_paint_screen_c
    cls.clear_dirty_c = swap_clear_dirty_c


def t2b_update_c(self: Any) -> str:
    """Emit T2BShape_update -- 1:1 with Python T2BShape.update.

    Static stack: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        annotate_c_docstrings("/* T2BShape_update -- 1:1 with Python T2BShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h} n_items={self.n_items} "
        f"justify={self.justify}.\n"
        " * Static child stack: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "/* TA_SHAPE_TAG_T2B; Class.enum_value */\n"
        "#define T2BShape_enum_value 5\n"
        "\n"
        "void T2BShape_update(Shape *self, uint32_t time_millis)\n"
        "{\n"
        "    T2BShape_struct *t2b;\n"
        "\n"
        "    (void)time_millis;\n"
        "    t2b = (T2BShape_struct *)self;\n"
        "    if (t2b == NULL || t2b->tag != T2BShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    t2b->dirty = 0;\n"
        "}\n")
    )


def t2b_draw_c(self: Any) -> str:
    """Emit T2BShape_draw -- 1:1 with Python T2BShape.draw."""
    return (
        annotate_c_docstrings("/* T2BShape_draw -- 1:1 with Python T2BShape.draw.\n"
        " * No time_millis. Size twin remains C ta_shape_t2b_compute_size.\n"
        " * Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef T2BShape_enum_value\n"
        "/* TA_SHAPE_TAG_T2B; Class.enum_value */\n"
        "#define T2BShape_enum_value 5\n"
        "#endif\n"
        "\n"
        "void T2BShape_draw(Shape *self)\n"
        "{\n"
        "    T2BShape_struct *t2b;\n"
        "\n"
        "    t2b = (T2BShape_struct *)self;\n"
        "    if (t2b == NULL || t2b->tag != T2BShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    t2b->dirty = 0;\n"
        "}\n")
    )


def t2b_dirty_c(self: Any) -> str:
    """Emit T2BShape_dirty -- 1:1 with Python T2BShape.any_dirty."""
    return annotate_c_docstrings(_pack_dirty_c(self, kind="T2B"))


def t2b_paint_local_c(self: Any) -> str:
    return annotate_c_docstrings(_pack_paint_local_c(self, kind="T2B"))


def t2b_paint_screen_c(self: Any) -> str:
    return annotate_c_docstrings(_content_paint_screen_c(self))


def t2b_clear_dirty_c(self: Any) -> str:
    return annotate_c_docstrings(_pack_clear_dirty_c(self, kind="T2B"))


def install_t2b(cls: Type[Any]) -> None:
    """Bind C emitters onto T2BShape as update_c / draw_c / dirty_c / paint."""
    cls.update_c = t2b_update_c
    cls.draw_c = t2b_draw_c
    cls.dirty_c = t2b_dirty_c
    cls.paint_local_c = t2b_paint_local_c
    cls.paint_screen_c = t2b_paint_screen_c
    cls.clear_dirty_c = t2b_clear_dirty_c


def xy_update_c(self: Any) -> str:
    """Emit XYShape_update -- 1:1 with Python XYShape.update.

    Absolute place: clears dirty on entry; time_millis does not mutate
    fields until an app rewrite of x/y.
    """
    return (
        annotate_c_docstrings("/* XYShape_update -- 1:1 with Python XYShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: x={self.x} y={self.y} child_idx={self.child_idx}\n"
        f" * share_child_pixmap={self.share_child_pixmap}.\n"
        " * Paint 2b only. Cannot nest in L2R/Viewport/T2B/Recolor/Swap.\n"
        " * IR tag 7; not TA_SD_TAG_XY=3.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "/* TA_SHAPE_TAG_XY; Class.enum_value */\n"
        f"#define XYShape_enum_value {TA_SHAPE_TAG_XY}\n"
        "\n"
        "void XYShape_update(Shape *self, uint32_t time_millis)\n"
        "{\n"
        "    XYShape_struct *xy;\n"
        "\n"
        "    (void)time_millis;\n"
        "    xy = (XYShape_struct *)self;\n"
        "    if (xy == NULL || xy->tag != XYShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    xy->dirty = 0;\n"
        "}\n")
    )


def xy_draw_c(self: Any) -> str:
    """Emit XYShape_draw -- 1:1 with Python XYShape.draw.

    Paint 2b glass write stub. No time_millis.
    """
    return (
        annotate_c_docstrings("/* XYShape_draw -- 1:1 with Python XYShape.draw.\n"
        " * No time_millis. Paint 2b: only XYShapes reach the screen.\n"
        " * Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Foreshadow: share_child_pixmap aliases the ContentShape child.\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef XYShape_enum_value\n"
        "/* TA_SHAPE_TAG_XY; Class.enum_value */\n"
        f"#define XYShape_enum_value {TA_SHAPE_TAG_XY}\n"
        "#endif\n"
        "\n"
        "void XYShape_draw(Shape *self)\n"
        "{\n"
        "    XYShape_struct *xy;\n"
        "\n"
        "    xy = (XYShape_struct *)self;\n"
        "    if (xy == NULL || xy->tag != XYShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    xy->dirty = 0;\n"
        "}\n")
    )


def xy_dirty_c(self: Any) -> str:
    """Emit XYShape_dirty -- 1:1 with Python XYShape.any_dirty.

    Place bit (coord move) OR the one ContentShape child.
    """
    return annotate_c_docstrings(_one_child_dirty_c(self, kind="XY"))


def xy_paint_local_c(self: Any) -> str:
    return annotate_c_docstrings(_one_child_paint_local_c(self, kind="XY"))


def xy_paint_screen_c(self: Any) -> str:
    return annotate_c_docstrings(_xy_paint_screen_c(self))


def xy_clear_dirty_c(self: Any) -> str:
    return annotate_c_docstrings(_one_child_clear_dirty_c(self, kind="XY"))


def install_xy(cls: Type[Any]) -> None:
    """Bind C emitters onto XYShape as update_c / draw_c / dirty_c / paint."""
    cls.update_c = xy_update_c
    cls.draw_c = xy_draw_c
    cls.dirty_c = xy_dirty_c
    cls.paint_local_c = xy_paint_local_c
    cls.paint_screen_c = xy_paint_screen_c
    cls.clear_dirty_c = xy_clear_dirty_c


def _leaf_dirty_c(self: Any) -> str:
    """Leaf: read the dirty bit. Target 1.5."""
    name: str = type(self).__name__
    fn: str = str(self.c_dirty_name)
    st: str = str(self.c_struct_name)
    enum: str = f"{name}_enum_value"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.any_dirty (leaf: dirty bit).\n"
        " * Target 1.5: leaf reads the dirty bit.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"int {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *s;\n"
        "\n"
        f"    s = ({st} *)self;\n"
        f"    if (s == NULL || s->tag != {enum}) {{\n"
        "        return 0;\n"
        "    }\n"
        "    return s->dirty != 0;\n"
        "}\n")
    )


def _one_child_dirty_c(self: Any, *, kind: str) -> str:
    """Own dirty bit or ContentShape child via shape_table_get."""
    name: str = type(self).__name__
    fn: str = str(self.c_dirty_name)
    st: str = str(self.c_struct_name)
    enum: str = f"{name}_enum_value"
    var: str = "xy" if kind == "XY" else "s"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.any_dirty.\n"
        f" * Target 1.5: {kind} own bit or recursive any on one child.\n"
        " * Recurses via ContentShape_dirty_dispatch (registered_shape_classes).\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"int {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *{var};\n"
        "\n"
        f"    {var} = ({st} *)self;\n"
        f"    if ({var} == NULL || {var}->tag != {enum}) {{\n"
        "        return 0;\n"
        "    }\n"
        f"    if ({var}->dirty != 0) {{\n"
        "        return 1;\n"
        "    }\n"
        "    {\n"
        f"        Shape *child = shape_table_get({var}->child_idx);\n"
        "        if (child == NULL || child->header.tag == 7u) {\n"
        "            return 0;\n"
        "        }\n"
        "        /* Leaf child: read its dirty field, as Python child_any_dirty does. */\n"
        "        if (child->header.tag == BitMapShape_enum_value) {\n"
        "            return child->header.dirty != 0;\n"
        "        }\n"
        "        return ContentShape_dirty_dispatch(child);\n"
        "    }\n"
        "}\n")
    )


def _pack_dirty_c(self: Any, *, kind: str) -> str:
    """Own dirty bit or any packed ContentShape child (L2R / T2B)."""
    name: str = type(self).__name__
    fn: str = str(self.c_dirty_name)
    st: str = str(self.c_struct_name)
    enum: str = f"{name}_enum_value"
    var: str = "p"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.any_dirty.\n"
        f" * Target 1.5: {kind} recursive any over packed ContentShape idxs.\n"
        " * Recurses via ir_check_pack_dirty -> ContentShape_dirty_dispatch.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"int {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *{var};\n"
        "\n"
        f"    {var} = ({st} *)self;\n"
        f"    if ({var} == NULL || {var}->tag != {enum}) {{\n"
        "        return 0;\n"
        "    }\n"
        f"    if ({var}->dirty != 0) {{\n"
        "        return 1;\n"
        "    }\n"
        f"    return ir_check_pack_dirty({var}->pack);\n"
        "}\n")
    )


def _leaf_paint_local_c(self: Any) -> str:
    """Leaf 2a: skip if not dirty; local bake; stay dirty."""
    name: str = type(self).__name__
    fn: str = str(self.c_paint_local_name)
    st: str = str(self.c_struct_name)
    dirty_fn: str = str(self.c_dirty_name)
    enum: str = f"{name}_enum_value"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.paint_local (leaf 2a).\n"
        " * Skip if not dirty. Local pixmap bake. Stay dirty.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *s;\n"
        "\n"
        f"    s = ({st} *)self;\n"
        f"    if (s == NULL || s->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        f"    if (!{dirty_fn}(self)) {{\n"
        "        return;\n"
        "    }\n"
        "    /* local pixmap bake; stay dirty */\n"
        "}\n")
    )


def _one_child_paint_local_c(self: Any, *, kind: str) -> str:
    """2a: skip if not dirty; recurse one ContentShape child; stay dirty."""
    name: str = type(self).__name__
    fn: str = str(self.c_paint_local_name)
    st: str = str(self.c_struct_name)
    dirty_fn: str = str(self.c_dirty_name)
    enum: str = f"{name}_enum_value"
    var: str = "xy" if kind == "XY" else "s"
    extra: str = (
        "    /* XY has no local glass; child bake only. Stay dirty. */\n"
        if kind == "XY"
        else "    /* local pixmap bake; stay dirty */\n"
    )
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.paint_local.\n"
        f" * Paint 2a: {kind} recurse one ContentShape child. Stay dirty.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *{var};\n"
        "\n"
        f"    {var} = ({st} *)self;\n"
        f"    if ({var} == NULL || {var}->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        f"    if (!{dirty_fn}(self)) {{\n"
        "        return;\n"
        "    }\n"
        f"    ContentShape_paint_local_dispatch("
        f"shape_table_get({var}->child_idx));\n"
        f"{extra}"
        "}\n")
    )


def _pack_paint_local_c(self: Any, *, kind: str) -> str:
    """2a: skip if not dirty; packed children; stay dirty."""
    name: str = type(self).__name__
    fn: str = str(self.c_paint_local_name)
    st: str = str(self.c_struct_name)
    dirty_fn: str = str(self.c_dirty_name)
    enum: str = f"{name}_enum_value"
    var: str = "p"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.paint_local.\n"
        f" * Paint 2a: {kind} packed ContentShape idxs. Stay dirty.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *{var};\n"
        "\n"
        f"    {var} = ({st} *)self;\n"
        f"    if ({var} == NULL || {var}->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        f"    if (!{dirty_fn}(self)) {{\n"
        "        return;\n"
        "    }\n"
        f"    ir_paint_pack_local({var}->pack);\n"
        "    /* local pixmap bake; stay dirty */\n"
        "}\n")
    )


def _swap_paint_local_c(self: Any) -> str:
    """2a: selected child only; stay dirty."""
    name: str = type(self).__name__
    fn: str = str(self.c_paint_local_name)
    st: str = str(self.c_struct_name)
    dirty_fn: str = str(self.c_dirty_name)
    enum: str = f"{name}_enum_value"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.paint_local.\n"
        " * Paint 2a: Swap follows the selected child. Stay dirty.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *sw;\n"
        "\n"
        f"    sw = ({st} *)self;\n"
        f"    if (sw == NULL || sw->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        f"    if (!{dirty_fn}(self)) {{\n"
        "        return;\n"
        "    }\n"
        "    if (sw->n != 0u && sw->active < sw->n) {\n"
        "        ContentShape_paint_local_dispatch("
        "shape_table_get(sw->child_idx[sw->active]));\n"
        "    }\n"
        "    /* local pixmap bake; stay dirty */\n"
        "}\n")
    )


def _content_paint_screen_c(self: Any) -> str:
    """Paint 2b: ContentShape does not write glass."""
    name: str = type(self).__name__
    fn: str = str(self.c_paint_screen_name)
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.paint_screen (content no-op).\n"
        " * Paint 2b: only XYShape writes the panel.\n"
        " */\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        "    (void)self;\n"
        "}\n")
    )


def _xy_paint_screen_c(self: Any) -> str:
    """Paint 2b: XY glass write stub; stay dirty until clear."""
    name: str = type(self).__name__
    fn: str = str(self.c_paint_screen_name)
    st: str = str(self.c_struct_name)
    dirty_fn: str = str(self.c_dirty_name)
    enum: str = f"{name}_enum_value"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.paint_screen.\n"
        " * Paint 2b: only XYShape writes the panel. Stay dirty until clear.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *xy;\n"
        "\n"
        f"    xy = ({st} *)self;\n"
        f"    if (xy == NULL || xy->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        f"    if (!{dirty_fn}(self)) {{\n"
        "        return;\n"
        "    }\n"
        "    /* glass write stub: xy->x, xy->y, xy->w, xy->h */\n"
        "}\n")
    )


def _leaf_clear_dirty_c(self: Any) -> str:
    name: str = type(self).__name__
    fn: str = str(self.c_clear_dirty_name)
    st: str = str(self.c_struct_name)
    enum: str = f"{name}_enum_value"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.clear_dirty (leaf). */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *s;\n"
        "\n"
        f"    s = ({st} *)self;\n"
        f"    if (s == NULL || s->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        "    s->dirty = 0;\n"
        "}\n")
    )


def _one_child_clear_dirty_c(self: Any, *, kind: str) -> str:
    name: str = type(self).__name__
    fn: str = str(self.c_clear_dirty_name)
    st: str = str(self.c_struct_name)
    enum: str = f"{name}_enum_value"
    var: str = "xy" if kind == "XY" else "s"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.clear_dirty.\n"
        f" * After paint 2b: {kind} child then own bit.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *{var};\n"
        "\n"
        f"    {var} = ({st} *)self;\n"
        f"    if ({var} == NULL || {var}->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        f"    ContentShape_clear_dirty_dispatch("
        f"shape_table_get({var}->child_idx));\n"
        f"    {var}->dirty = 0;\n"
        "}\n")
    )


def _pack_clear_dirty_c(self: Any, *, kind: str) -> str:
    name: str = type(self).__name__
    fn: str = str(self.c_clear_dirty_name)
    st: str = str(self.c_struct_name)
    enum: str = f"{name}_enum_value"
    var: str = "p"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.clear_dirty.\n"
        f" * After paint 2b: {kind} packed children then own bit.\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *{var};\n"
        "\n"
        f"    {var} = ({st} *)self;\n"
        f"    if ({var} == NULL || {var}->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        f"    ir_clear_pack_dirty({var}->pack);\n"
        f"    {var}->dirty = 0;\n"
        "}\n")
    )


def _swap_clear_dirty_c(self: Any) -> str:
    name: str = type(self).__name__
    fn: str = str(self.c_clear_dirty_name)
    st: str = str(self.c_struct_name)
    enum: str = f"{name}_enum_value"
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {name}.clear_dirty.\n"
        " * Selected child only (idle children keep dirty).\n"
        " */\n"
        f"#ifndef {enum}\n"
        "/* Class.enum_value */\n"
        f"#define {enum} {int(type(self).enum_value)}\n"
        "#endif\n"
        "\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        f"    {st} *sw;\n"
        "\n"
        f"    sw = ({st} *)self;\n"
        f"    if (sw == NULL || sw->tag != {enum}) {{\n"
        "        return;\n"
        "    }\n"
        "    if (sw->n != 0u && sw->active < sw->n) {\n"
        "        ContentShape_clear_dirty_dispatch("
        "shape_table_get(sw->child_idx[sw->active]));\n"
        "    }\n"
        "    sw->dirty = 0;\n"
        "}\n")
    )


def _enum_define(leaf: Type[Any]) -> str:
    name: str = leaf.__name__
    value: int = int(leaf.enum_value)
    return (
        f"#ifndef {name}_enum_value\n"
        f"/* Class.enum_value */\n"
        f"#define {name}_enum_value {value}\n"
        f"#endif\n"
    )


def _forward_decls(leaf: Type[Any]) -> str:
    update_name: str = str(leaf.c_update_name)
    draw_name: str = str(leaf.c_draw_name)
    dirty_name: str = str(leaf.c_dirty_name)
    paint_local_name: str = str(leaf.c_paint_local_name)
    paint_screen_name: str = str(leaf.c_paint_screen_name)
    clear_dirty_name: str = str(leaf.c_clear_dirty_name)
    return (
        f"void {update_name}(Shape *self, uint32_t time_millis);\n"
        f"void {draw_name}(Shape *self);\n"
        f"int {dirty_name}(Shape *self);\n"
        f"void {paint_local_name}(Shape *self);\n"
        f"void {paint_screen_name}(Shape *self);\n"
        f"void {clear_dirty_name}(Shape *self);\n"
    )


def _py_dispatch_name(cls: Type[Any]) -> str:
    """Python class whose dispatch_* this C switch twins."""
    if cls.__name__ == "XYShapeBase":
        return "XYShape"
    return str(cls.__name__)


def _c_dispatch_fn(cls: Type[Any], kind: str) -> str:
    """C name of a paint or dirty dispatch function, such as Shape_paint_local_dispatch."""
    return f"{_py_dispatch_name(cls)}_{kind}_dispatch"


def emit_content_reject_c(cls: Type[Any]) -> str:
    """Emit ir_content_reject_xy_tag / ir_tag_is_content / assert helper.

    Content composites (L2R/Viewport/T2B/Recolor/Swap) must call this when
    they see a child tag. Generated dispatch cannot quietly allow XY-in-L2R.
    dirty_c uses the same two lists of shape classes: the ContentShape
    classes, and the XYShape class. Each class becomes one switch case.
    """
    from .shape import ContentShape

    content_cases: list[str] = []
    for leaf in registered_shape_classes(ContentShape):
        name = leaf.__name__
        value = int(leaf.enum_value)
        content_cases.append(f"    /* {value} */\n    case {name}_enum_value:")
    cases_body = "\n".join(content_cases) if content_cases else "    /* none */"
    _ = cls
    return (
        annotate_c_docstrings("/* ir_content_reject_xy_tag -- content composites must not see XY.\n"
        " * 1:1 with Python require_content_child (TypeError on XYShape).\n"
        f" * TA_SHAPE_TAG_XY={TA_SHAPE_TAG_XY} (IR); not TA_SD_TAG_XY=3.\n"
        " * dirty_c walks registered_shape_classes(ContentShape), not Shape union.\n"
        " */\n"
        "#ifndef TA_SHAPE_TAG_XY\n"
        f"#define TA_SHAPE_TAG_XY {TA_SHAPE_TAG_XY}\n"
        "#endif\n"
        "\n"
        "int ir_content_reject_xy_tag(uint8_t child_tag)\n"
        "{\n"
        "    return child_tag == (uint8_t)TA_SHAPE_TAG_XY;\n"
        "}\n"
        "\n"
        "int ir_tag_is_content(uint8_t tag)\n"
        "{\n"
        "    switch (tag) {\n"
        f"{cases_body}\n"
        "        return 1;\n"
        "    default:\n"
        "        return 0;\n"
        "    }\n"
        "}\n"
        "\n"
        "void ir_content_assert_child_tag(uint8_t child_tag)\n"
        "{\n"
        "    /* C tag reject: XY cannot nest in L2R/Viewport/T2B/Recolor/Swap. */\n"
        "    assert(!ir_content_reject_xy_tag(child_tag) &&\n"
        '           "XYShape cannot nest in content composite");\n'
        "}\n")
    )


def emit_update_dispatch_c(cls: Type[Any]) -> str:
    """Emit update_all -- 1:1 with Python module-level update_all.

    Walks registered_shape_classes(cls) and switches on Class.enum_value.
    ContentShape: bake tags only. XYShapeBase: paint 2b. Shape: union.
    The Shape version is the top-level function update_all.
    """
    py_name = _py_dispatch_name(cls)
    fn = _c_dispatch_fn(cls, "update")
    if cls.__name__ == "Shape":
        fn = "update_all"
    leaves: list[Type[Any]] = list(registered_shape_classes(cls))
    cases: list[str] = []
    for leaf in leaves:
        name = leaf.__name__
        update_name = str(leaf.c_update_name)
        value = int(leaf.enum_value)
        cases.append(
            f"    /* {value} */\n"
            f"    case {name}_enum_value:\n"
            f"        {update_name}(self, time_millis);\n"
            f"        break;"
        )
    body: str = "\n".join(cases) if cases else "    /* no registered shape classes */"
    twin: str = (
        "Python update_all"
        if cls.__name__ == "Shape"
        else f"Python {py_name}.dispatch_update"
    )
    old_alias: str = ""
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with {twin}.\n"
        " * Call update once on each shape stored in the 10-bit shape table,\n"
        f" * indexes 0..{TA_SHAPE_MAX - 1}. Empty slots are skipped.\n"
        " * Takes time_millis and no shape argument.\n"
        " * For each stored shape, switch on its tag and call that shape\n"
        " * class's update. The registered shape classes supply those cases.\n"
        " * Dirty is a per-class field (cleared in the callee). No bool return.\n"
        " */\n"
        f"void {fn}(uint32_t time_millis)\n"
        "{\n"
        "    unsigned idx;\n"
        "    Shape *self;\n"
        "    Shape_struct *s;\n"
        "\n"
        "    for (idx = 0u; idx < IR_SHAPE_TABLE_SLOTS; idx++) {\n"
        "        self = shape_table_get(idx);\n"
        "        if (self == NULL) {\n"
        "            continue;\n"
        "        }\n"
        "        s = (Shape_struct *)self;\n"
        "        switch (s->tag) {\n"
        f"{body}\n"
        "        default:\n"
        "            break;\n"
        "        }\n"
        "    }\n"
        "}\n"
        f"{old_alias}")
    )


def emit_draw_dispatch_c(cls: Type[Any]) -> str:
    """Emit draw_all -- 1:1 with Python module-level draw_all.

    No time_millis. Walks registered_shape_classes(cls).
    draw_all calls draw once on each shape stored in the shape table.
    Paint 2b writes only XYShape to the screen. Paint 2a bakes local
    pixmaps. The Shape version is the top-level function draw_all.
    """
    py_name = _py_dispatch_name(cls)
    fn = _c_dispatch_fn(cls, "draw")
    if cls.__name__ == "Shape":
        fn = "draw_all"
    leaves: list[Type[Any]] = list(registered_shape_classes(cls))
    cases: list[str] = []
    for leaf in leaves:
        name = leaf.__name__
        draw_name = str(leaf.c_draw_name)
        value = int(leaf.enum_value)
        cases.append(
            f"    /* {value} */\n"
            f"    case {name}_enum_value:\n"
            f"        {draw_name}(self);\n"
            f"        break;"
        )
    body: str = "\n".join(cases) if cases else "    /* no registered shape classes */"
    twin: str = (
        "Python draw_all"
        if cls.__name__ == "Shape"
        else f"Python {py_name}.dispatch_draw"
    )
    old_alias: str = ""
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with {twin}.\n"
        " * No time_millis and no shape argument.\n"
        " * Call draw once on each shape stored in the 10-bit shape table,\n"
        f" * indexes 0..{TA_SHAPE_MAX - 1}. Empty slots are skipped.\n"
        " * For each stored shape, switch on its tag and call that shape\n"
        " * class's draw. The registered shape classes supply those cases.\n"
        " * Dirty is cleared at end of the per-class draw phase.\n"
        " */\n"
        f"void {fn}(void)\n"
        "{\n"
        "    unsigned idx;\n"
        "    Shape *self;\n"
        "    Shape_struct *s;\n"
        "\n"
        "    for (idx = 0u; idx < IR_SHAPE_TABLE_SLOTS; idx++) {\n"
        "        self = shape_table_get(idx);\n"
        "        if (self == NULL) {\n"
        "            continue;\n"
        "        }\n"
        "        s = (Shape_struct *)self;\n"
        "        switch (s->tag) {\n"
        f"{body}\n"
        "        default:\n"
        "            break;\n"
        "        }\n"
        "    }\n"
        "}\n"
        f"{old_alias}")
    )


def emit_dirty_dispatch_c(cls: Type[Any]) -> str:
    """Emit is_dirty -- 1:1 with Python module-level is_dirty(shape).

    Walks registered_shape_classes(cls).
    ContentShape_dirty_dispatch is content recursion only (no XY).
    XYShape_dirty_dispatch is paint-2b roots.
    The Shape version is the top-level function is_dirty.
    """
    py_name = _py_dispatch_name(cls)
    fn = _c_dispatch_fn(cls, "dirty")
    if cls.__name__ == "Shape":
        fn = "is_dirty"
    leaves: list[Type[Any]] = list(registered_shape_classes(cls))
    cases: list[str] = []
    for leaf in leaves:
        name = leaf.__name__
        dirty_name = str(leaf.c_dirty_name)
        value = int(leaf.enum_value)
        cases.append(
            f"    /* {value} */\n"
            f"    case {name}_enum_value:\n"
            f"        return {dirty_name}(self);"
        )
    body: str = "\n".join(cases) if cases else "    /* no registered shape classes */"
    twin: str = (
        "Python is_dirty(shape)"
        if cls.__name__ == "Shape"
        else f"Python {py_name}.dispatch_dirty"
    )
    arg: str = "shape" if cls.__name__ == "Shape" else "self"
    cases = [case.replace(f"(self)", f"({arg})") for case in cases]
    body = "\n".join(cases) if cases else "    /* no registered shape classes */"
    old_alias = ""
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with {twin}.\n"
        " * Dirty query for the one shape passed in.\n"
        " * Switch on tag == Class.enum_value.\n"
        " * Leaf bit; composites recurse any; Swap selected.\n"
        " * The query does not change the dirty field.\n"
        " * Walks registered_shape_classes (ContentShape vs XYShape split).\n"
        " */\n"
        f"int {fn}(Shape *{arg})\n"
        "{\n"
        "    Shape_struct *s;\n"
        "\n"
        f"    s = (Shape_struct *){arg};\n"
        "    if (s == NULL) {\n"
        "        return 0;\n"
        "    }\n"
        "    switch (s->tag) {\n"
        f"{body}\n"
        "    default:\n"
        "        return 0;\n"
        "    }\n"
        "}\n"
        f"{old_alias}")
    )


def emit_pack_any_dirty_c(cls: Type[Any]) -> str:
    """L2R/T2B shapepack: fold over packed children and ask whether any is dirty."""
    _ = cls
    return (
        annotate_c_docstrings("/* ir_fold_check_dirty -- fold callback for ir_check_pack_dirty.\n"
        " * Arguments:\n"
        " *   acc: in, 1 if an earlier child was dirty, otherwise 0, stored as void *\n"
        " *   shape: in, child shape from the packed list\n"
        " * Returns: 1 as void * if acc or this child is dirty, otherwise 0. */\n"
        "static void *ir_fold_check_dirty(void *acc, Shape *shape)\n"
        "{\n"
        "    if (acc != NULL) {\n"
        "        return acc;\n"
        "    }\n"
        "    if (shape != NULL) {\n"
        "        /* A BitMapShape child has no children, so its dirty field is\n"
        "         * the whole answer. Read that field here, as Python\n"
        "         * child_any_dirty does, so a pass over every shape calls the\n"
        "         * leaf dirty query once. */\n"
        "        if (shape->header.tag == BitMapShape_enum_value) {\n"
        "            if (shape->header.dirty != 0) {\n"
        "                return (void *)1;\n"
        "            }\n"
        "        } else if (ContentShape_dirty_dispatch(shape)) {\n"
        "            return (void *)1;\n"
        "        }\n"
        "    }\n"
        "    return NULL;\n"
        "}\n"
        "\n"
        "/* ir_check_pack_dirty -- L2R/T2B shapepack: recursive any ContentShape.\n"
        " * The packed list stays packed and is visited by shapepack_foldl.\n"
        " * Arguments:\n"
        " *   pack: in, packed list of child shape indexes\n"
        " * Returns: 1 if any child is dirty, otherwise 0. */\n"
        "int ir_check_pack_dirty(const uint32_t *pack)\n"
        "{\n"
        "    return shapepack_foldl(pack, ir_fold_check_dirty, NULL) != NULL;\n"
        "}\n")
    )


def _emit_void_tag_dispatch_c(
    cls: Type[Any],
    *,
    kind: str,
    attr: str,
    py_method: str,
    comment: str,
) -> str:
    """Switch dispatch calling leaf.c_{attr}_name (void)."""
    py_name = _py_dispatch_name(cls)
    fn = _c_dispatch_fn(cls, kind)
    if kind in ("dirty",):
        leaves: list[Type[Any]] = list(registered_shape_classes(cls))
    elif kind in ("clear_dirty",):
        leaves = list(registered_shape_classes(cls))
    else:
        leaves = list(registered_shape_classes(cls))
    cases: list[str] = []
    for leaf in leaves:
        name = leaf.__name__
        callee = str(getattr(leaf, attr))
        value = int(leaf.enum_value)
        cases.append(
            f"    /* {value} */\n"
            f"    case {name}_enum_value:\n"
            f"        {callee}(self);\n"
            f"        break;"
        )
    body: str = "\n".join(cases) if cases else "    /* no registered shape classes */"
    _ = py_method
    return (
        annotate_c_docstrings(f"/* {fn} -- 1:1 with Python {py_name}.{py_method}.\n"
        f" * {comment}\n"
        " */\n"
        f"void {fn}(Shape *self)\n"
        "{\n"
        "    Shape_struct *s;\n"
        "\n"
        "    s = (Shape_struct *)self;\n"
        "    if (s == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    switch (s->tag) {\n"
        f"{body}\n"
        "    default:\n"
        "        break;\n"
        "    }\n"
        "}\n")
    )


def emit_paint_local_dispatch_c(cls: Type[Any]) -> str:
    """Emit *_paint_local_dispatch -- 1:1 with Python cls.dispatch_paint_local."""
    return annotate_c_docstrings(_emit_void_tag_dispatch_c(
        cls,
        kind="paint_local",
        attr="c_paint_local_name",
        py_method="dispatch_paint_local",
        comment="Paint 2a: local pixmap bake. Stay dirty. No glass.",
    ))


def emit_paint_screen_dispatch_c(cls: Type[Any]) -> str:
    """Emit *_paint_screen_dispatch -- 1:1 with Python cls.dispatch_paint_screen."""
    return annotate_c_docstrings(_emit_void_tag_dispatch_c(
        cls,
        kind="paint_screen",
        attr="c_paint_screen_name",
        py_method="dispatch_paint_screen",
        comment="Paint 2b: only XYShape writes the panel. Content is a no-op.",
    ))


def emit_clear_dirty_dispatch_c(cls: Type[Any]) -> str:
    """Emit *_clear_dirty_dispatch -- 1:1 with Python cls.dispatch_clear_dirty."""
    return annotate_c_docstrings(_emit_void_tag_dispatch_c(
        cls,
        kind="clear_dirty",
        attr="c_clear_dirty_name",
        py_method="dispatch_clear_dirty",
        comment="After paint 2b: recurse like dirty(), then clear own bit.",
    ))


def emit_pack_paint_local_c(cls: Type[Any]) -> str:
    """L2R/T2B shapepack: fold over packed children and paint each local pixmap."""
    _ = cls
    return (
        annotate_c_docstrings("/* ir_fold_paint_local -- fold callback for ir_paint_pack_local.\n"
        " * Arguments:\n"
        " *   acc: inout, accumulator, unchanged\n"
        " *   shape: inout, child shape whose local pixmap is baked\n"
        " * Returns: acc. */\n"
        "static void *ir_fold_paint_local(void *acc, Shape *shape)\n"
        "{\n"
        "    if (shape != NULL) {\n"
        "        ContentShape_paint_local_dispatch(shape);\n"
        "    }\n"
        "    return acc;\n"
        "}\n"
        "\n"
        "/* ir_paint_pack_local -- L2R/T2B shapepack: paint 2a each ContentShape.\n"
        " * The packed list stays packed and is visited by shapepack_foldl.\n"
        " * Arguments:\n"
        " *   pack: in, packed list of child shape indexes\n"
        " * Returns: nothing. */\n"
        "void ir_paint_pack_local(const uint32_t *pack)\n"
        "{\n"
        "    (void)shapepack_foldl(pack, ir_fold_paint_local, NULL);\n"
        "}\n")
    )


def emit_pack_clear_dirty_c(cls: Type[Any]) -> str:
    """L2R/T2B shapepack: fold over packed children and clear each dirty field."""
    _ = cls
    return (
        annotate_c_docstrings("/* ir_fold_clear_dirty -- fold callback for ir_clear_pack_dirty.\n"
        " * Arguments:\n"
        " *   acc: inout, accumulator, unchanged\n"
        " *   shape: inout, child shape whose dirty field is cleared\n"
        " * Returns: acc. */\n"
        "static void *ir_fold_clear_dirty(void *acc, Shape *shape)\n"
        "{\n"
        "    if (shape != NULL) {\n"
        "        ContentShape_clear_dirty_dispatch(shape);\n"
        "    }\n"
        "    return acc;\n"
        "}\n"
        "\n"
        "/* ir_clear_pack_dirty -- L2R/T2B shapepack: clear dirty on each ContentShape.\n"
        " * The packed list stays packed and is visited by shapepack_foldl.\n"
        " * Arguments:\n"
        " *   pack: in, packed list of child shape indexes\n"
        " * Returns: nothing. */\n"
        "void ir_clear_pack_dirty(const uint32_t *pack)\n"
        "{\n"
        "    (void)shapepack_foldl(pack, ir_fold_clear_dirty, NULL);\n"
        "}\n")
    )


def emit_dispatch_c(cls: Type[Any]) -> str:
    """Emit the dispatch compilation unit (struct + forwards + switches).

    When cls is Shape: union switch plus ContentShape / XYShape splits,
    the C tag-reject helper, assembled dirty(), and shapepack any-dirty.
    """
    from .shape import ContentShape, Shape, XYShapeBase

    inst: Any = cls()
    parts: list[str] = [
        f"/* {type(inst).c_struct_name} is defined in ta_shape_dispatch.h. */",
        "",
    ]
    for leaf in registered_shape_classes(cls):
        parts.append(_enum_define(leaf).rstrip())
        parts.append(_forward_decls(leaf).rstrip())
        parts.append("")
    if cls is Shape:
        parts.append(emit_content_reject_c(cls).rstrip())
        parts.append("")
    parts.append(emit_update_dispatch_c(cls).rstrip())
    parts.append("")
    parts.append(emit_draw_dispatch_c(cls).rstrip())
    parts.append("")
    parts.append(emit_dirty_dispatch_c(cls).rstrip())
    parts.append("")
    parts.append(emit_paint_local_dispatch_c(cls).rstrip())
    parts.append("")
    parts.append(emit_paint_screen_dispatch_c(cls).rstrip())
    parts.append("")
    parts.append(emit_clear_dirty_dispatch_c(cls).rstrip())
    parts.append("")
    if cls is Shape:
        parts.append(emit_dirty_dispatch_c(ContentShape).rstrip())
        parts.append("")
        parts.append(emit_paint_local_dispatch_c(ContentShape).rstrip())
        parts.append("")
        parts.append(emit_paint_screen_dispatch_c(ContentShape).rstrip())
        parts.append("")
        parts.append(emit_clear_dirty_dispatch_c(ContentShape).rstrip())
        parts.append("")
        parts.append(emit_dirty_dispatch_c(XYShapeBase).rstrip())
        parts.append("")
        parts.append(emit_paint_local_dispatch_c(XYShapeBase).rstrip())
        parts.append("")
        parts.append(emit_paint_screen_dispatch_c(XYShapeBase).rstrip())
        parts.append("")
        parts.append(emit_clear_dirty_dispatch_c(XYShapeBase).rstrip())
        parts.append("")
        parts.append(emit_pack_any_dirty_c(cls).rstrip())
        parts.append("")
        parts.append(emit_pack_paint_local_c(cls).rstrip())
        parts.append("")
        parts.append(emit_pack_clear_dirty_c(cls).rstrip())
        parts.append("")
    return annotate_c_docstrings("\n".join(parts))


def install_dispatch(cls: Type[Any]) -> None:
    """Bind dispatch emitters onto Shape / ContentShape / XYShapeBase."""
    cls.emit_update_dispatch_c = classmethod(emit_update_dispatch_c)
    cls.emit_draw_dispatch_c = classmethod(emit_draw_dispatch_c)
    cls.emit_dirty_dispatch_c = classmethod(emit_dirty_dispatch_c)
    cls.emit_paint_local_dispatch_c = classmethod(emit_paint_local_dispatch_c)
    cls.emit_paint_screen_dispatch_c = classmethod(emit_paint_screen_dispatch_c)
    cls.emit_clear_dirty_dispatch_c = classmethod(emit_clear_dirty_dispatch_c)
    cls.emit_dispatch_c = classmethod(emit_dispatch_c)
    cls.emit_content_reject_c = classmethod(emit_content_reject_c)
    cls.emit_pack_any_dirty_c = classmethod(emit_pack_any_dirty_c)
    cls.emit_pack_paint_local_c = classmethod(emit_pack_paint_local_c)
    cls.emit_pack_clear_dirty_c = classmethod(emit_pack_clear_dirty_c)
