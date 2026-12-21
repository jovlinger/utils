/* RecolorShape: wrap a child; remap exact from RGB -> to RGB; keep a2. */
#ifndef SPINME_TA_SHAPE_RECOLOR_H
#define SPINME_TA_SHAPE_RECOLOR_H

#include "ta_uilayout.h"

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum {
    TA_SHAPE_TAG_RECOLOR = 6
};

/*
 * Same w/h as the child after bake. Each child pixel whose RGB equals
 * (from_r6,from_g6,from_b6) is rewritten to (to_r6,to_g6,to_b6) with the
 * original a2 unchanged. TRANSPARENT holes and non-matching RGB pass through.
 * Example: from white (0x3f,0x3f,0x3f) -> to (0x30,0x28,0x18) yellowish mid
 * grey (a "666 -> 345" style remap on a 0..6 dial scaled into r6).
 */
typedef struct ta_shape_recolor {
    uint8_t tag; /* TA_SHAPE_TAG_RECOLOR */
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels; /* bake target; caller-owned */
    unsigned child_idx;  /* BitMap / L2R / Viewport / nested Recolor */
    uint8_t from_r6;
    uint8_t from_g6;
    uint8_t from_b6;
    uint8_t to_r6;
    uint8_t to_g6;
    uint8_t to_b6;
} ta_shape_recolor_t;

/*
 * Require child with pixels; set w/h from child; fill pixels with remapped
 * copy. -1 if child missing / no pixels / rc->pixels NULL.

 * Arguments:
 *   rc: inout, ta_shape_recolor_t *rc
 * Returns: int. */
int ta_shape_recolor_bake(ta_shape_recolor_t *rc);

#ifdef __cplusplus
}
#endif

#endif
