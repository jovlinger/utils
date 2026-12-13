/* Waveshare follow-UI application layer (not shape library).
 *
 * Owns update_enum values and the timed-update switch: clock represent,
 * title viewport scroll, and (later) string binds from globals. Library
 * shape bake/draw must not include this file. */
#ifndef SPINME_TA_WS_UI_H
#define SPINME_TA_WS_UI_H

#include "ta_draw_update.h"
#include "ta_viewport.h"

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Application update_enum values (0 shared with TA_UPD_NOOP). */
enum {
    TA_WS_UPD_NOOP = TA_UPD_NOOP,
    TA_WS_UPD_REPRESENT_TIME = 1, /* rewrite clock L2R pack from hhmmss */
    TA_WS_UPD_TITLE_SCROLL = 2    /* advance title Viewport.ox only */
    /* Future: TA_WS_UPD_BIND_ZONE / ARTIST / ALBUM / TITLE from globals */
};

typedef struct ta_ws_update_ctx {
    /* Clock: scene->clock_hhmmss is source; optional mirror for glass slot. */
    char *clock_text_mirror; /* 9 bytes or NULL */
    char clock_prev[9];      /* last applied; skip pack rewrite if equal */

    /* Title scroll (product TITLE viewport over wide L2R). */
    ta_shape_viewport_t *title_vp;
    uint16_t title_content_w; /* child L2R width; 0 = no scroll */
    uint16_t title_view_w;
    int16_t scroll_step_px;
    /* Out: set by handler when defs changed (glass may bump stats). */
    int did_clock;
    int did_scroll;
} ta_ws_update_ctx_t;

/* One node: switch(update_enum). Defs + dirty only. */
int ta_ws_update_node(ta_draw_scene_t *scene, ta_draw_node_t *node, void *ctx);

#ifdef __cplusplus
}
#endif
#endif
