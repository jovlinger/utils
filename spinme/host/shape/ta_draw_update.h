/* Draw.update walker (library): defs + dirty only (no pixmap mutation).
 *
 * Application code supplies the per-node handler (switch on update_enum).
 * Library knows only how to walk the scene and mark dirty / shadow. */
#ifndef SPINME_TA_DRAW_UPDATE_H
#define SPINME_TA_DRAW_UPDATE_H

#include "ta_shape_l2r.h"
#include "ta_uilayout.h"

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Library-reserved: handler may treat 0 as no-op. App enums start at 1+. */
enum { TA_UPD_NOOP = 0 };

typedef struct ta_draw_node {
    unsigned shape_idx;
    uint8_t update_enum; /* app-defined; 0 = NOOP */
    /* Static shadow: idxs of higher shapes dirtied when this is dirty. */
    const unsigned *shadow_higher;
    size_t shadow_n;
} ta_draw_node_t;

typedef struct ta_draw_scene {
    ta_uilayout_t *uilo;
    uint8_t *accept_hit; /* unused here; parallel array */
    size_t n_uilo;
    ta_draw_node_t *nodes;
    size_t n_nodes;
    /* Clock digits glyph idxs '0'..'9' for represent-time (10 entries). */
    unsigned digit_glyph[10];
    unsigned colon_glyph; /* ':' glyph idx; 0 falls back to digit_glyph[0] */
    char clock_hhmmss[9]; /* "HH:MM:SS" + NUL; input to represent-time */
} ta_draw_scene_t;

typedef int (*ta_draw_update_fn)(ta_draw_scene_t *scene, ta_draw_node_t *node,
                                void *ctx);

/* Mark shape + matching UILayouts dirty; then shadow_higher.
 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   shape_idx: in, unsigned shape_idx
 * Returns: nothing. */
void ta_draw_mark_dirty(ta_draw_scene_t *scene, unsigned shape_idx);
/* ta_draw_propagate_shadow -- Ta draw propagate shadow.
 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   n: in, const ta_draw_node_t *n
 * Returns: nothing. */
void ta_draw_propagate_shadow(ta_draw_scene_t *scene, const ta_draw_node_t *n);

/*
 * Walk nodes farthest->nearest; call fn for each (incl. NOOP -- app decides).
 * Never touches *pixels. Returns 0 ok, -1 if fn fails or args bad.

 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   fn: in, ta_draw_update_fn fn
 *   ctx: inout, void *ctx
 * Returns: int. */
int ta_draw_update(ta_draw_scene_t *scene, ta_draw_update_fn fn, void *ctx);

#ifdef __cplusplus
}
#endif
#endif
