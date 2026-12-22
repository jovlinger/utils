"""C emitters for application UI compose (not library shape tags).

Loaded onto TitleCompose as update_c / draw_c and FollowChrome as
update_c / draw_c / paint_c. Separate from shapes/emitters_c.py so
lib vs app stay layered.

C comment style: put /* ... */ on its own line immediately ahead of the
statement or declarator it documents (never trailing on the same line).
"""

from __future__ import annotations
from ..c_docstrings import annotate_c_docstrings

from typing import Any, List, Type

from ..shape import TA_SHAPE_MAX


def _nest_name(nest: int) -> str:
    from .title import TitleRecolorNest

    if nest == TitleRecolorNest.OUTSIDE:
        return "OUTSIDE"
    if nest == TitleRecolorNest.INSIDE:
        return "INSIDE"
    return "OFF"


def title_update_c(self: Any) -> str:
    """Emit TitleCompose_update -- 1:1 with Python TitleCompose.update."""
    nest_name = _nest_name(int(self.nest))
    return (
        annotate_c_docstrings("/* TitleCompose_update -- 1:1 with Python TitleCompose.update.\n"
        " * App layer (not a library tag). self is TitleCompose_struct.\n"
        f" * Table is Shape_struct *[TA_SHAPE_MAX={TA_SHAPE_MAX}] (10-bit idx).\n"
        f" * This instance: nest={nest_name} l2r_idx={self.l2r_idx}"
        f" vp_idx={self.vp_idx} rc_idx={self.rc_idx}.\n"
        " * Product analog: ta_draw_glass title_wire_graph / nest enums.\n"
        " * Dirty lives on the library shapes in the table, not on this app.\n"
        " */\n"
        "#define TitleCompose_NEST_OFF 0\n"
        "#define TitleCompose_NEST_OUTSIDE 1\n"
        "#define TitleCompose_NEST_INSIDE 2\n"
        "\n"
        "/* TitleCompose_child_prefix is defined in ta_shape_dispatch.h. */\n"
        "\n"
        "void TitleCompose_wire(TitleCompose_struct *app);\n"
        "\n"
        "void TitleCompose_wire(TitleCompose_struct *app)\n"
        "{\n"
        "    TitleCompose_child_prefix *vp;\n"
        "    TitleCompose_child_prefix *rc;\n"
        "\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    vp = (TitleCompose_child_prefix *)app->table[app->vp_idx];\n"
        "    rc = (TitleCompose_child_prefix *)app->table[app->rc_idx];\n"
        "    if (vp == NULL || rc == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    if (app->nest == TitleCompose_NEST_OUTSIDE) {\n"
        "        vp->child_idx = app->l2r_idx;\n"
        "        rc->child_idx = app->vp_idx;\n"
        "    } else if (app->nest == TitleCompose_NEST_INSIDE) {\n"
        "        rc->child_idx = app->l2r_idx;\n"
        "        vp->child_idx = app->rc_idx;\n"
        "    } else {\n"
        "        vp->child_idx = app->l2r_idx;\n"
        "        rc->child_idx = app->l2r_idx;\n"
        "    }\n"
        "}\n"
        "\n"
        "void TitleCompose_update(TitleCompose_struct *self, uint32_t time_millis)\n"
        "{\n"
        "    TitleCompose_struct *app;\n"
        "\n"
        "    app = self;\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    TitleCompose_wire(app);\n"
        "    {\n"
        "        unsigned copy_i;\n"
        "        for (copy_i = 0u; copy_i < IR_SHAPE_TABLE_SLOTS; copy_i++) {\n"
        "            shape_table_set(copy_i, app->table[copy_i]);\n"
        "        }\n"
        "    }\n"
        "    update_all(time_millis);\n"
        "}\n")
    )


def title_draw_c(self: Any) -> str:
    """Emit TitleCompose_draw -- 1:1 with Python TitleCompose.draw."""
    return (
        annotate_c_docstrings("/* TitleCompose_draw -- 1:1 with Python TitleCompose.draw.\n"
        " * No time_millis. Walks L2R, Viewport, Recolor slots.\n"
        " */\n"
        "void TitleCompose_draw(TitleCompose_struct *self)\n"
        "{\n"
        "    TitleCompose_struct *app;\n"
        "\n"
        "    app = self;\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    {\n"
        "        unsigned copy_i;\n"
        "        for (copy_i = 0u; copy_i < IR_SHAPE_TABLE_SLOTS; copy_i++) {\n"
        "            shape_table_set(copy_i, app->table[copy_i]);\n"
        "        }\n"
        "    }\n"
        "    draw_all();\n"
        "}\n")
    )


def install_title(cls: Type[Any]) -> None:
    """Bind C emitters onto TitleCompose as update_c / draw_c."""
    cls.update_c = title_update_c
    cls.draw_c = title_draw_c


def _slot_xy_comment(self: Any) -> str:
    """Instance xy comments (own-line) for TITLE/BASE/ZONE baked coords."""
    x: List[int] = [int(v) for v in self.x]
    y: List[int] = [int(v) for v in self.y]
    return (
        f" * This instance: nest={_nest_name(int(self.nest))}"
        f" TITLE xy=({x[4]},{y[4]})"
        f" ZONE xy=({x[1]},{y[1]})"
        f" BASE xy=({x[0]},{y[0]}).\n"
    )


def follow_update_c(self: Any) -> str:
    """Emit FollowChrome_update -- 1:1 with Python FollowChrome.update."""
    from ..shape import TA_SHAPE_MAX

    return (
        annotate_c_docstrings("/* FollowChrome_update -- 1:1 with Python FollowChrome.update.\n"
        " * App layer (not a library tag). self is FollowChrome_struct.\n"
        f" * Table is Shape_struct *[TA_SHAPE_MAX={TA_SHAPE_MAX}] (10-bit idx).\n"
        + _slot_xy_comment(self)
        + " * Product analog: ta_follow_chrome + title_wire_graph.\n"
        " * Dirty lives on library shapes / XY slots, not on this app.\n"
        " */\n"
        "/* TA_FOLLOW_N */\n"
        "#define FollowChrome_N 10\n"
        "/* TA_FOLLOW_TITLE */\n"
        "#define FollowChrome_TITLE 4\n"
        "/* TA_GLASS_TITLE_RC_OUTSIDE */\n"
        "#define FollowChrome_NEST_OUTSIDE 1\n"
        "\n"
        "/* FollowChrome_title_prefix and FollowChrome_xy_prefix are defined\n"
        " * in ta_shape_dispatch.h. */\n"
        "\n"
        "void TitleCompose_update(TitleCompose_struct *self, uint32_t time_millis);\n"
        "void TitleCompose_draw(TitleCompose_struct *self);\n"
        "void FollowChrome_wire_xy(FollowChrome_struct *app);\n"
        "void *FollowChrome_fold_xy(FollowChrome_struct *app, shapepack_fold_fn fun, void *acc);\n"
        "\n"
        "/* FollowChrome_fold_xy -- fold over the XYShape roots for paint 2b.\n"
        " * 1:1 with Python FollowChrome.fold_xy.\n"
        " * Copies app->table into the 10-bit shape table, stores app->xy_idx\n"
        " * as a shapepack on static root 63, then recursively traces from\n"
        " * the static roots with idx < 64 (ir_fold_xy_roots).\n"
        " * The roots stay in that packed list; no unpacked root array is built.\n"
        " * Arguments:\n"
        " *   app: in, FollowChrome application struct\n"
        " *   fun: in, callback fun(acc, xy_shape)\n"
        " *   acc: in, initial accumulator\n"
        " * Returns: accumulator after the last XYShape root.\n"
        " */\n"
        "void *FollowChrome_fold_xy(FollowChrome_struct *app, shapepack_fold_fn fun, void *acc)\n"
        "{\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return acc;\n"
        "    }\n"
        "    {\n"
        "        unsigned copy_i;\n"
        "        for (copy_i = 0u; copy_i < IR_SHAPE_TABLE_SLOTS; copy_i++) {\n"
        "            shape_table_set(copy_i, app->table[copy_i]);\n"
        "        }\n"
        "    }\n"
        "    if (ir_set_static_root_list(IR_XY_ROOT_LIST_IDX, app->xy_idx, FollowChrome_N) != 0) {\n"
        "        return acc;\n"
        "    }\n"
        "    return ir_fold_xy_roots(fun, acc);\n"
        "}\n"
        "\n"
        "void FollowChrome_wire_xy(FollowChrome_struct *app)\n"
        "{\n"
        "    unsigned i;\n"
        "    FollowChrome_xy_prefix *xy;\n"
        "    unsigned title_root;\n"
        "\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    if (app->nest == FollowChrome_NEST_OUTSIDE) {\n"
        "        title_root = app->rc_idx;\n"
        "    } else {\n"
        "        title_root = app->vp_idx;\n"
        "    }\n"
        "    app->content_idx[FollowChrome_TITLE] = title_root;\n"
        "    for (i = 0u; i < FollowChrome_N; i++) {\n"
        "        xy = (FollowChrome_xy_prefix *)app->table[app->xy_idx[i]];\n"
        "        if (xy == NULL) {\n"
        "            continue;\n"
        "        }\n"
        "        xy->x = app->x[i];\n"
        "        xy->y = app->y[i];\n"
        "        xy->w = app->w[i];\n"
        "        xy->h = app->h[i];\n"
        "        xy->child_idx = app->content_idx[i];\n"
        "    }\n"
        "}\n"
        "\n"
        "void FollowChrome_update(FollowChrome_struct *self, uint32_t time_millis)\n"
        "{\n"
        "    FollowChrome_struct *app;\n"
        "    FollowChrome_title_prefix title;\n"
        "\n"
        "    app = self;\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    title.nest = app->nest;\n"
        "    title.l2r_idx = app->l2r_idx;\n"
        "    title.vp_idx = app->vp_idx;\n"
        "    title.rc_idx = app->rc_idx;\n"
        "    title.table = app->table;\n"
        "    FollowChrome_wire_xy(app);\n"
        "    /* TitleCompose_update updates each shape in the table, including XY roots. */\n"
        "    TitleCompose_update((TitleCompose_struct *)&title, time_millis);\n"
        "}\n")
    )


def follow_draw_c(self: Any) -> str:
    """Emit FollowChrome_draw -- 1:1 with Python FollowChrome.draw."""
    _ = self
    return (
        annotate_c_docstrings("/* FollowChrome_draw -- 1:1 with Python FollowChrome.draw.\n"
        " * No time_millis. TITLE compose then XY roots in z-order.\n"
        " */\n"
        "void FollowChrome_draw(FollowChrome_struct *self)\n"
        "{\n"
        "    FollowChrome_struct *app;\n"
        "    FollowChrome_title_prefix title;\n"
        "\n"
        "    app = self;\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    title.nest = app->nest;\n"
        "    title.l2r_idx = app->l2r_idx;\n"
        "    title.vp_idx = app->vp_idx;\n"
        "    title.rc_idx = app->rc_idx;\n"
        "    title.table = app->table;\n"
        "    /* TitleCompose_draw draws each shape in the table, including XY roots. */\n"
        "    TitleCompose_draw((TitleCompose_struct *)&title);\n"
        "}\n")
    )


def follow_paint_c(self: Any) -> str:
    """Emit FollowChrome_paint -- 1:1 with Python FollowChrome.paint."""
    _ = self
    return (
        annotate_c_docstrings("/* FollowChrome_fold_paint_local -- bake the local pixmap of one XYShape root.\n"
        " * Arguments:\n"
        " *   acc: inout, accumulator, unchanged\n"
        " *   shape: inout, XYShape root\n"
        " * Returns: acc. */\n"
        "static void *FollowChrome_fold_paint_local(void *acc, Shape *shape)\n"
        "{\n"
        "    if (shape != NULL) {\n"
        "        XYShape_paint_local_dispatch(shape);\n"
        "    }\n"
        "    return acc;\n"
        "}\n"
        "\n"
        "/* FollowChrome_fold_paint_screen -- write one XYShape root to the screen.\n"
        " * Arguments:\n"
        " *   acc: inout, accumulator, unchanged\n"
        " *   shape: in, XYShape root\n"
        " * Returns: acc. */\n"
        "static void *FollowChrome_fold_paint_screen(void *acc, Shape *shape)\n"
        "{\n"
        "    if (shape != NULL) {\n"
        "        XYShape_paint_screen_dispatch(shape);\n"
        "    }\n"
        "    return acc;\n"
        "}\n"
        "\n"
        "/* FollowChrome_fold_clear_dirty -- clear dirty on one XYShape root.\n"
        " * Arguments:\n"
        " *   acc: inout, accumulator, unchanged\n"
        " *   shape: inout, XYShape root whose dirty field is set to 0\n"
        " * Returns: acc. */\n"
        "static void *FollowChrome_fold_clear_dirty(void *acc, Shape *shape)\n"
        "{\n"
        "    if (shape != NULL) {\n"
        "        XYShape_clear_dirty_dispatch(shape);\n"
        "    }\n"
        "    return acc;\n"
        "}\n"
        "\n"
        "/* FollowChrome_paint -- 1:1 with Python FollowChrome.paint.\n"
        " * Target: 2a all XY local, 2b all XY screen (z-order), then clear.\n"
        " */\n"
        "void FollowChrome_paint(FollowChrome_struct *self)\n"
        "{\n"
        "    FollowChrome_struct *app;\n"
        "\n"
        "    app = self;\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    FollowChrome_wire_xy(app);\n"
        "    /* Three folds over the reached XYShape roots, in z-order.\n"
        "     * The packed root list is not copied into an unpacked array. */\n"
        "    (void)FollowChrome_fold_xy(app, FollowChrome_fold_paint_local, NULL);\n"
        "    (void)FollowChrome_fold_xy(app, FollowChrome_fold_paint_screen, NULL);\n"
        "    (void)FollowChrome_fold_xy(app, FollowChrome_fold_clear_dirty, NULL);\n"
        "}\n")
    )


def install_follow(cls: Type[Any]) -> None:
    """Bind C emitters onto FollowChrome as update_c / draw_c / paint_c."""
    cls.update_c = follow_update_c
    cls.draw_c = follow_draw_c
    cls.paint_c = follow_paint_c
