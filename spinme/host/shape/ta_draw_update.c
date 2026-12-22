#include "ta_draw_update.h"

/* ta_draw_mark_dirty -- Ta draw mark dirty.
 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   shape_idx: in, unsigned shape_idx
 * Returns: nothing. */
void ta_draw_mark_dirty(ta_draw_scene_t *scene, unsigned shape_idx) {
    size_t i;
    ta_shape_bitmap_t *hdr;

    if (scene == NULL) {
        return;
    }
    hdr = ta_shape_table_get(shape_idx);
    if (hdr != NULL) {
        hdr->dirty = 1;
    }
    for (i = 0; i < scene->n_uilo; i++) {
        if (ta_uilo_shape(scene->uilo[i]) == shape_idx) {
            scene->uilo[i] = ta_uilo_set_dirty(scene->uilo[i], 1);
        }
    }
}

/* ta_draw_propagate_shadow -- Ta draw propagate shadow.
 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   n: in, const ta_draw_node_t *n
 * Returns: nothing. */
void ta_draw_propagate_shadow(ta_draw_scene_t *scene, const ta_draw_node_t *n) {
    size_t i;

    if (scene == NULL || n == NULL) {
        return;
    }
    for (i = 0; i < n->shadow_n; i++) {
        ta_draw_mark_dirty(scene, n->shadow_higher[i]);
    }
}

/* ta_draw_update -- Ta draw update.
 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   fn: in, ta_draw_update_fn fn
 *   ctx: inout, void *ctx
 * Returns: int. */
int ta_draw_update(ta_draw_scene_t *scene, ta_draw_update_fn fn, void *ctx) {
    size_t i;

    if (scene == NULL || fn == NULL) {
        return -1;
    }
    for (i = 0; i < scene->n_nodes; i++) {
        if (fn(scene, &scene->nodes[i], ctx) != 0) {
            return -1;
        }
    }
    return 0;
}
