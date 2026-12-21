#include "ta_shape_recolor.h"

/* ta_shape_recolor_bake -- Ta shape recolor bake.
 * Arguments:
 *   rc: inout, ta_shape_recolor_t *rc
 * Returns: int. */
int ta_shape_recolor_bake(ta_shape_recolor_t *rc) {
    ta_shape_bitmap_t *child;
    size_t n;
    size_t i;
    uint8_t fr;
    uint8_t fg;
    uint8_t fb;
    uint8_t tr;
    uint8_t tg;
    uint8_t tb;

    if (rc == NULL || rc->tag != TA_SHAPE_TAG_RECOLOR || rc->pixels == NULL) {
        return -1;
    }
    child = ta_shape_table_get(rc->child_idx);
    if (child == NULL || child->pixels == NULL || child->w == 0 ||
        child->h == 0) {
        return -1;
    }
    rc->w = child->w;
    rc->h = child->h;
    n = (size_t)rc->w * (size_t)rc->h;
    fr = (uint8_t)(rc->from_r6 & 63u);
    fg = (uint8_t)(rc->from_g6 & 63u);
    fb = (uint8_t)(rc->from_b6 & 63u);
    tr = (uint8_t)(rc->to_r6 & 63u);
    tg = (uint8_t)(rc->to_g6 & 63u);
    tb = (uint8_t)(rc->to_b6 & 63u);
    for (i = 0; i < n; i++) {
        ta_pack66_t px = child->pixels[i];
        uint8_t r;
        uint8_t g;
        uint8_t b;
        uint8_t a;

        if (px == TA_PACK66_TRANSPARENT) {
            rc->pixels[i] = TA_PACK66_TRANSPARENT;
            continue;
        }
        ta_unpack66(px, &r, &g, &b, &a);
        if (r == fr && g == fg && b == fb) {
            rc->pixels[i] = ta_pack66_rgba(tr, tg, tb, a);
        } else {
            rc->pixels[i] = px;
        }
    }
    return 0;
}
