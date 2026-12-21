#include "ta_ws_ui.h"

#include "ta_draw_phase1.h" /* TA_PHASE1_SCROLL_GAP */
#include "ta_shape_l2r.h"

#include <string.h>

/* update_represent_time -- Update represent time.
 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   n: inout, ta_draw_node_t *n
 *   ws: inout, ta_ws_update_ctx_t *ws
 * Returns: int. */
static int update_represent_time(ta_draw_scene_t *scene, ta_draw_node_t *n,
                                 ta_ws_update_ctx_t *ws) {
    ta_shape_l2r_t *l2r;
    unsigned idxs[16];
    size_t nidx = 0;
    size_t i;
    size_t nw = 0;
    char ch;
    ta_pack66_t *keep_px;

    if (ws != NULL && strcmp(scene->clock_hhmmss, ws->clock_prev) == 0) {
        return 0; /* same second: leave pack alone */
    }
    l2r = (ta_shape_l2r_t *)(void *)ta_shape_table_get(n->shape_idx);
    if (l2r == NULL || l2r->tag != TA_SHAPE_TAG_L2R || l2r->pack == NULL) {
        return -1;
    }
    for (i = 0; scene->clock_hhmmss[i] != '\0' && nidx < 16; i++) {
        ch = scene->clock_hhmmss[i];
        if (ch >= '0' && ch <= '9') {
            unsigned g = scene->digit_glyph[(unsigned)(ch - '0')];
            if (g == 0) {
                return -1;
            }
            idxs[nidx++] = g;
        } else if (ch == ':') {
            unsigned g = scene->colon_glyph != 0 ? scene->colon_glyph
                                                 : scene->digit_glyph[0];
            if (g == 0) {
                return -1;
            }
            idxs[nidx++] = g;
        } else {
            return -1;
        }
    }
    keep_px = l2r->pixels;
    if (ta_shapepack_encode((uint32_t *)(void *)l2r->pack, 8, &nw, idxs, nidx,
                            TA_PACK_TAG_4x7) != 0) {
        return -1;
    }
    l2r->n_items = nidx;
    l2r->kernings = NULL;
    if (ta_shape_l2r_compute_size(l2r) != 0) {
        return -1;
    }
    l2r->pixels = keep_px; /* defs only -- pixmap pointer/bytes untouched */

    if (ws != NULL) {
        memcpy(ws->clock_prev, scene->clock_hhmmss, 9);
        if (ws->clock_text_mirror != NULL) {
            memcpy(ws->clock_text_mirror, scene->clock_hhmmss, 9);
        }
        ws->did_clock = 1;
    }
    ta_draw_mark_dirty(scene, n->shape_idx);
    ta_draw_propagate_shadow(scene, n);
    return 0;
}

/*
 * Title Viewport.ox from clock: ox = ((now_ms / scroll_ms) * step) % period.
 * No incremental "move"; same now_ms => same ox => no dirty.

 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   n: inout, ta_draw_node_t *n
 *   ws: inout, ta_ws_update_ctx_t *ws
 * Returns: int. */
static int update_title_scroll(ta_draw_scene_t *scene, ta_draw_node_t *n,
                               ta_ws_update_ctx_t *ws) {
    int period;
    int ox;
    uint64_t ticks;

    if (ws == NULL || ws->title_vp == NULL) {
        return 0;
    }
    if (ws->title_content_w <= ws->title_view_w || ws->scroll_ms == 0u ||
        ws->scroll_step_px == 0u) {
        return 0;
    }
    period = (int)ws->title_content_w + TA_PHASE1_SCROLL_GAP;
    if (period <= 0) {
        return 0;
    }
    ticks = ws->now_ms / (uint64_t)ws->scroll_ms;
    ox = (int)((ticks * (uint64_t)ws->scroll_step_px) % (uint64_t)period);
    if ((int16_t)ox == ws->title_vp->ox) {
        return 0; /* nothing changed: caller may skip title repaint */
    }
    ws->title_vp->ox = (int16_t)ox;
    ws->title_vp->dirty = 1;
    ws->did_title = 1;
    ta_draw_mark_dirty(scene, n->shape_idx);
    ta_draw_propagate_shadow(scene, n);
    return 0;
}

/* ta_ws_update_node -- Ta ws update node.
 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   node: inout, ta_draw_node_t *node
 *   ctx: inout, void *ctx
 * Returns: int. */
int ta_ws_update_node(ta_draw_scene_t *scene, ta_draw_node_t *node, void *ctx) {
    ta_ws_update_ctx_t *ws = (ta_ws_update_ctx_t *)ctx;

    if (scene == NULL || node == NULL) {
        return -1;
    }
    switch (node->update_enum) {
    case TA_WS_UPD_NOOP:
        return 0;
    case TA_WS_UPD_REPRESENT_TIME:
        return update_represent_time(scene, node, ws);
    case TA_WS_UPD_TITLE_SCROLL:
        return update_title_scroll(scene, node, ws);
    default:
        return -1;
    }
}
