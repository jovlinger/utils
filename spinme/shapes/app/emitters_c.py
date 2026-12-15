"""C emitters for application UI compose (not library shape tags).

Loaded onto TitleCompose as update_c / draw_c. Separate from
shapes/emitters_c.py so lib vs app stay layered.
"""

from __future__ import annotations

from typing import Any, Type

from ..constants import TA_SHAPE_MAX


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
        "/* TitleCompose_update -- 1:1 with Python TitleCompose.update.\n"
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
        "typedef struct TitleCompose_child_prefix {\n"
        "    uint8_t tag;\n"
        "    uint8_t dirty;\n"
        "    uint16_t w;\n"
        "    uint16_t h;\n"
        "    ta_pack66_t *pixels;\n"
        "    unsigned child_idx;\n"
        "} TitleCompose_child_prefix;\n"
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
        "void TitleCompose_update(void *self, uint32_t time_millis)\n"
        "{\n"
        "    TitleCompose_struct *app;\n"
        "\n"
        "    app = (TitleCompose_struct *)self;\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    TitleCompose_wire(app);\n"
        "    Shape_update_dispatch(app->table[app->l2r_idx], time_millis);\n"
        "    Shape_update_dispatch(app->table[app->vp_idx], time_millis);\n"
        "    Shape_update_dispatch(app->table[app->rc_idx], time_millis);\n"
        "}\n"
    )


def title_draw_c(self: Any) -> str:
    """Emit TitleCompose_draw -- 1:1 with Python TitleCompose.draw."""
    return (
        "/* TitleCompose_draw -- 1:1 with Python TitleCompose.draw.\n"
        " * No time_millis. Walks L2R, Viewport, Recolor slots.\n"
        " */\n"
        "void TitleCompose_draw(void *self)\n"
        "{\n"
        "    TitleCompose_struct *app;\n"
        "\n"
        "    app = (TitleCompose_struct *)self;\n"
        "    if (app == NULL || app->table == NULL) {\n"
        "        return;\n"
        "    }\n"
        "    Shape_draw_dispatch(app->table[app->l2r_idx]);\n"
        "    Shape_draw_dispatch(app->table[app->vp_idx]);\n"
        "    Shape_draw_dispatch(app->table[app->rc_idx]);\n"
        "}\n"
    )


def install_title(cls: Type[Any]) -> None:
    """Bind C emitters onto TitleCompose as update_c / draw_c."""
    cls.update_c = title_update_c
    cls.draw_c = title_draw_c
