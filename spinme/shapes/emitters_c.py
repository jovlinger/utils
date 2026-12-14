"""C emitters bound onto shape classes as update_c / draw_c.

Class defs load this module (see viewport.py, bitmap.py, l2r.py,
recolor.py, swap.py, t2b.py) so emitted C is not defined next to the
Python update/draw bodies. Shape loads emit_*_dispatch_c from here too.
Make depends on this file to regen shapes/generated/*.gen.c.
"""

from __future__ import annotations

from typing import Any, Type

from .constants import TA_SHAPE_MAX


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
        "/* ViewportShape_update -- 1:1 with Python ViewportShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: motion={motion_name} millisperpix={self.millisperpix}.\n"
        " * Product analog (ta_ws_ui.c update_title_scroll):\n"
        " *   ox = ((now_ms / scroll_ms) * step) % (content_w + GAP)\n"
        " * millisperpix stands in for scroll_ms/step (ms per 1px).\n"
        " * Window w stands in for period until content_w lives on the struct.\n"
        " * Dirty: cleared on entry, set if ox changed. No bool return.\n"
        " */\n"
        "#define ViewportShape_enum_value 3  "
        "/* TA_SHAPE_TAG_VIEWPORT; Class.enum_value */\n"
        "enum {\n"
        "    VIEWPORT_MOTION_NONE = 0,\n"
        "    VIEWPORT_MOTION_LEFT2RIGHT = 1\n"
        "};\n"
        "\n"
        "void ViewportShape_update(void *self, uint32_t time_millis)\n"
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
        "        return; /* same now => quiet, like did_title=0 */\n"
        "    }\n"
        "    vp->ox = ox_new;\n"
        "    vp->dirty = 1;\n"
        "}\n"
    )


def viewport_draw_c(self: Any) -> str:
    """Emit ViewportShape_draw -- 1:1 with Python ViewportShape.draw.

    No time_millis. Bbox/higher-Z skip is a stub. Clears dirty at end.
    """
    return (
        "/* ViewportShape_draw -- 1:1 with Python ViewportShape.draw.\n"
        " * No time_millis. Full bake twin remains C ta_viewport_bake.\n"
        " * Bbox skip stub: if this shape bbox and overlapping higher-Z\n"
        " * bboxes are not dirty, skip redraw. Not implemented.\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef ViewportShape_enum_value\n"
        "#define ViewportShape_enum_value 3  "
        "/* TA_SHAPE_TAG_VIEWPORT; Class.enum_value */\n"
        "#endif\n"
        "\n"
        "void ViewportShape_draw(void *self)\n"
        "{\n"
        "    ViewportShape_struct *vp;\n"
        "\n"
        "    vp = (ViewportShape_struct *)self;\n"
        "    if (vp == NULL || vp->tag != ViewportShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    vp->dirty = 0;\n"
        "}\n"
    )


def install_viewport(cls: Type[Any]) -> None:
    """Bind C emitters onto ViewportShape as update_c / draw_c."""
    cls.update_c = viewport_update_c
    cls.draw_c = viewport_draw_c


def bitmap_update_c(self: Any) -> str:
    """Emit BitMapShape_update -- 1:1 with Python BitMapShape.update.

    Static bitmap: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        "/* BitMapShape_update -- 1:1 with Python BitMapShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h}.\n"
        " * Static pixmap: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "#define BitMapShape_enum_value 1  "
        "/* TA_SHAPE_TAG_BITMAP; Class.enum_value */\n"
        "\n"
        "void BitMapShape_update(void *self, uint32_t time_millis)\n"
        "{\n"
        "    BitMapShape_struct *bm;\n"
        "\n"
        "    (void)time_millis;\n"
        "    bm = (BitMapShape_struct *)self;\n"
        "    if (bm == NULL || bm->tag != BitMapShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    bm->dirty = 0;\n"
        "}\n"
    )


def bitmap_draw_c(self: Any) -> str:
    """Emit BitMapShape_draw -- 1:1 with Python BitMapShape.draw."""
    return (
        "/* BitMapShape_draw -- 1:1 with Python BitMapShape.draw.\n"
        " * No time_millis. Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef BitMapShape_enum_value\n"
        "#define BitMapShape_enum_value 1  "
        "/* TA_SHAPE_TAG_BITMAP; Class.enum_value */\n"
        "#endif\n"
        "\n"
        "void BitMapShape_draw(void *self)\n"
        "{\n"
        "    BitMapShape_struct *bm;\n"
        "\n"
        "    bm = (BitMapShape_struct *)self;\n"
        "    if (bm == NULL || bm->tag != BitMapShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    bm->dirty = 0;\n"
        "}\n"
    )


def install_bitmap(cls: Type[Any]) -> None:
    """Bind C emitters onto BitMapShape as update_c / draw_c."""
    cls.update_c = bitmap_update_c
    cls.draw_c = bitmap_draw_c


def l2r_update_c(self: Any) -> str:
    """Emit L2RShape_update -- 1:1 with Python L2RShape.update.

    Static row: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        "/* L2RShape_update -- 1:1 with Python L2RShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h} n_items={self.n_items}.\n"
        " * Static child row: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "#define L2RShape_enum_value 2  "
        "/* TA_SHAPE_TAG_L2R; Class.enum_value */\n"
        "\n"
        "void L2RShape_update(void *self, uint32_t time_millis)\n"
        "{\n"
        "    L2RShape_struct *l2r;\n"
        "\n"
        "    (void)time_millis;\n"
        "    l2r = (L2RShape_struct *)self;\n"
        "    if (l2r == NULL || l2r->tag != L2RShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    l2r->dirty = 0;\n"
        "}\n"
    )


def l2r_draw_c(self: Any) -> str:
    """Emit L2RShape_draw -- 1:1 with Python L2RShape.draw."""
    return (
        "/* L2RShape_draw -- 1:1 with Python L2RShape.draw.\n"
        " * No time_millis. Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef L2RShape_enum_value\n"
        "#define L2RShape_enum_value 2  "
        "/* TA_SHAPE_TAG_L2R; Class.enum_value */\n"
        "#endif\n"
        "\n"
        "void L2RShape_draw(void *self)\n"
        "{\n"
        "    L2RShape_struct *l2r;\n"
        "\n"
        "    l2r = (L2RShape_struct *)self;\n"
        "    if (l2r == NULL || l2r->tag != L2RShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    l2r->dirty = 0;\n"
        "}\n"
    )


def install_l2r(cls: Type[Any]) -> None:
    """Bind C emitters onto L2RShape as update_c / draw_c."""
    cls.update_c = l2r_update_c
    cls.draw_c = l2r_draw_c


def recolor_update_c(self: Any) -> str:
    """Emit RecolorShape_update -- 1:1 with Python RecolorShape.update.

    Static remap: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        "/* RecolorShape_update -- 1:1 with Python RecolorShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h} child_idx={self.child_idx}\n"
        f" * from=({self.from_r6},{self.from_g6},{self.from_b6})"
        f" to=({self.to_r6},{self.to_g6},{self.to_b6}).\n"
        " * Static from/to remap: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "#define RecolorShape_enum_value 6  "
        "/* TA_SHAPE_TAG_RECOLOR; Class.enum_value */\n"
        "\n"
        "void RecolorShape_update(void *self, uint32_t time_millis)\n"
        "{\n"
        "    RecolorShape_struct *rc;\n"
        "\n"
        "    (void)time_millis;\n"
        "    rc = (RecolorShape_struct *)self;\n"
        "    if (rc == NULL || rc->tag != RecolorShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    rc->dirty = 0;\n"
        "}\n"
    )


def recolor_draw_c(self: Any) -> str:
    """Emit RecolorShape_draw -- 1:1 with Python RecolorShape.draw."""
    return (
        "/* RecolorShape_draw -- 1:1 with Python RecolorShape.draw.\n"
        " * No time_millis. Full bake twin remains C ta_shape_recolor_bake.\n"
        " * Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef RecolorShape_enum_value\n"
        "#define RecolorShape_enum_value 6  "
        "/* TA_SHAPE_TAG_RECOLOR; Class.enum_value */\n"
        "#endif\n"
        "\n"
        "void RecolorShape_draw(void *self)\n"
        "{\n"
        "    RecolorShape_struct *rc;\n"
        "\n"
        "    rc = (RecolorShape_struct *)self;\n"
        "    if (rc == NULL || rc->tag != RecolorShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    rc->dirty = 0;\n"
        "}\n"
    )


def install_recolor(cls: Type[Any]) -> None:
    """Bind C emitters onto RecolorShape as update_c / draw_c."""
    cls.update_c = recolor_update_c
    cls.draw_c = recolor_draw_c


def swap_update_c(self: Any) -> str:
    """Emit SwapShape_update -- 1:1 with Python SwapShape.update.

    Static swap: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        "/* SwapShape_update -- 1:1 with Python SwapShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h} n={self.n} "
        f"active={self.active}.\n"
        " * Static active index: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "#define SwapShape_enum_value 4  "
        "/* TA_SHAPE_TAG_SWAP; Class.enum_value */\n"
        "\n"
        "void SwapShape_update(void *self, uint32_t time_millis)\n"
        "{\n"
        "    SwapShape_struct *sw;\n"
        "\n"
        "    (void)time_millis;\n"
        "    sw = (SwapShape_struct *)self;\n"
        "    if (sw == NULL || sw->tag != SwapShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    sw->dirty = 0;\n"
        "}\n"
    )


def swap_draw_c(self: Any) -> str:
    """Emit SwapShape_draw -- 1:1 with Python SwapShape.draw."""
    return (
        "/* SwapShape_draw -- 1:1 with Python SwapShape.draw.\n"
        " * No time_millis. Bind twin remains C ta_shape_swap_bind.\n"
        " * Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef SwapShape_enum_value\n"
        "#define SwapShape_enum_value 4  "
        "/* TA_SHAPE_TAG_SWAP; Class.enum_value */\n"
        "#endif\n"
        "\n"
        "void SwapShape_draw(void *self)\n"
        "{\n"
        "    SwapShape_struct *sw;\n"
        "\n"
        "    sw = (SwapShape_struct *)self;\n"
        "    if (sw == NULL || sw->tag != SwapShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    sw->dirty = 0;\n"
        "}\n"
    )


def install_swap(cls: Type[Any]) -> None:
    """Bind C emitters onto SwapShape as update_c / draw_c."""
    cls.update_c = swap_update_c
    cls.draw_c = swap_draw_c


def t2b_update_c(self: Any) -> str:
    """Emit T2BShape_update -- 1:1 with Python T2BShape.update.

    Static stack: clears dirty on entry; time_millis does not mutate fields.
    """
    return (
        "/* T2BShape_update -- 1:1 with Python T2BShape.update.\n"
        " * Zero Python runtime. self is a pointer into the static 10-bit\n"
        f" * idx table (TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        f" * This instance: w={self.w} h={self.h} n_items={self.n_items} "
        f"justify={self.justify}.\n"
        " * Static child stack: no time-driven field changes.\n"
        " * Dirty: cleared on entry. No bool return.\n"
        " */\n"
        "#define T2BShape_enum_value 5  "
        "/* TA_SHAPE_TAG_T2B; Class.enum_value */\n"
        "\n"
        "void T2BShape_update(void *self, uint32_t time_millis)\n"
        "{\n"
        "    T2BShape_struct *t2b;\n"
        "\n"
        "    (void)time_millis;\n"
        "    t2b = (T2BShape_struct *)self;\n"
        "    if (t2b == NULL || t2b->tag != T2BShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    t2b->dirty = 0;\n"
        "}\n"
    )


def t2b_draw_c(self: Any) -> str:
    """Emit T2BShape_draw -- 1:1 with Python T2BShape.draw."""
    return (
        "/* T2BShape_draw -- 1:1 with Python T2BShape.draw.\n"
        " * No time_millis. Size twin remains C ta_shape_t2b_compute_size.\n"
        " * Bbox/higher-Z skip stub (same contract as Viewport).\n"
        " * Dirty is cleared at end of the draw phase.\n"
        " */\n"
        "#ifndef T2BShape_enum_value\n"
        "#define T2BShape_enum_value 5  "
        "/* TA_SHAPE_TAG_T2B; Class.enum_value */\n"
        "#endif\n"
        "\n"
        "void T2BShape_draw(void *self)\n"
        "{\n"
        "    T2BShape_struct *t2b;\n"
        "\n"
        "    t2b = (T2BShape_struct *)self;\n"
        "    if (t2b == NULL || t2b->tag != T2BShape_enum_value) {\n"
        "        return;\n"
        "    }\n"
        "    /* Bbox skip stub: whole-shape bbox vs higher-Z overlap. */\n"
        "    t2b->dirty = 0;\n"
        "}\n"
    )


def install_t2b(cls: Type[Any]) -> None:
    """Bind C emitters onto T2BShape as update_c / draw_c."""
    cls.update_c = t2b_update_c
    cls.draw_c = t2b_draw_c


def _enum_define(leaf: Type[Any]) -> str:
    name: str = leaf.__name__
    value: int = int(leaf.enum_value)
    return (
        f"#ifndef {name}_enum_value\n"
        f"#define {name}_enum_value {value}  "
        f"/* Class.enum_value */\n"
        f"#endif\n"
    )


def _forward_decls(leaf: Type[Any]) -> str:
    name: str = leaf.__name__
    update_name: str = str(leaf.c_update_name)
    draw_name: str = str(leaf.c_draw_name)
    return (
        f"void {update_name}(void *self, uint32_t time_millis);\n"
        f"void {draw_name}(void *self);\n"
    )


def emit_update_dispatch_c(cls: Type[Any]) -> str:
    """Emit Shape_update_dispatch -- 1:1 with Python Shape.dispatch_update.

    Walks cls.walk_registered() and switches on Class.enum_value.
    """
    leaves: list[Type[Any]] = list(cls.walk_registered())
    cases: list[str] = []
    for leaf in leaves:
        name = leaf.__name__
        update_name = str(leaf.c_update_name)
        value = int(leaf.enum_value)
        cases.append(
            f"    case {name}_enum_value: /* {value} */\n"
            f"        {update_name}(self, time_millis);\n"
            f"        break;"
        )
    body: str = "\n".join(cases) if cases else "    /* no registered shape classes */"
    return (
        "/* Shape_update_dispatch -- 1:1 with Python Shape.dispatch_update.\n"
        " * Switch on tag == Class.enum_value; call that class's update.\n"
        " * self is a pointer into the static 10-bit idx table "
        f"(TA_SHAPE_MAX={TA_SHAPE_MAX}).\n"
        " * Dirty is a per-class field (cleared in the callee). No bool return.\n"
        " */\n"
        "void Shape_update_dispatch(void *self, uint32_t time_millis)\n"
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
        "}\n"
    )


def emit_draw_dispatch_c(cls: Type[Any]) -> str:
    """Emit Shape_draw_dispatch -- 1:1 with Python Shape.dispatch_draw.

    No time_millis. Walks cls.walk_registered().
    """
    leaves: list[Type[Any]] = list(cls.walk_registered())
    cases: list[str] = []
    for leaf in leaves:
        name = leaf.__name__
        draw_name = str(leaf.c_draw_name)
        value = int(leaf.enum_value)
        cases.append(
            f"    case {name}_enum_value: /* {value} */\n"
            f"        {draw_name}(self);\n"
            f"        break;"
        )
    body: str = "\n".join(cases) if cases else "    /* no registered shape classes */"
    return (
        "/* Shape_draw_dispatch -- 1:1 with Python Shape.dispatch_draw.\n"
        " * No time_millis. Switch on tag == Class.enum_value.\n"
        " * Dirty is cleared at end of the per-class draw phase.\n"
        " */\n"
        "void Shape_draw_dispatch(void *self)\n"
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
        "}\n"
    )


def emit_dispatch_c(cls: Type[Any]) -> str:
    """Emit the dispatch compilation unit (struct + forwards + switches)."""
    inst: Any = cls()
    parts: list[str] = [
        inst.struct_c().rstrip(),
        "",
    ]
    for leaf in cls.walk_registered():
        parts.append(_enum_define(leaf).rstrip())
        parts.append(_forward_decls(leaf).rstrip())
        parts.append("")
    parts.append(emit_update_dispatch_c(cls).rstrip())
    parts.append("")
    parts.append(emit_draw_dispatch_c(cls).rstrip())
    parts.append("")
    return "\n".join(parts)


def install_dispatch(cls: Type[Any]) -> None:
    """Bind dispatch emitters onto Shape as classmethods."""
    cls.emit_update_dispatch_c = classmethod(emit_update_dispatch_c)
    cls.emit_draw_dispatch_c = classmethod(emit_draw_dispatch_c)
    cls.emit_dispatch_c = classmethod(emit_dispatch_c)
