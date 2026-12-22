/* ShapeT2B: top-to-bottom stack of child bitmaps / L2Rs with H justify. */
#ifndef SPINME_TA_SHAPE_T2B_H
#define SPINME_TA_SHAPE_T2B_H

#include "ta_shape_l2r.h"

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum {
    TA_SHAPE_TAG_T2B = 5
};

/* Horizontal placement of each child within the T2B exterior. */
enum {
    TA_T2B_JUSTIFY_LEFT = 0,
    TA_T2B_JUSTIFY_CENTER = 1,
    TA_T2B_JUSTIFY_RIGHT = 2
};

typedef struct ta_shape_t2b {
    uint8_t tag; /* TA_SHAPE_TAG_T2B */
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels; /* bake target; may be NULL until phase1 */
    const uint32_t *pack; /* shapepack of child idxs (BitMap or L2R) */
    const int8_t *kernings; /* signed vertical gap after each item */
    size_t n_items;
    uint8_t justify; /* TA_T2B_JUSTIFY_* */
    /*
     * Circle edge fit for LEFT/RIGHT (CENTER ignores). 0 = off: children
     * sit on the left / right of the T2B box. Non-zero: top-left (LEFT) or
     * top-right (RIGHT) corner of each child sits on the circle of this
     * radius centered at (circle_cx, circle_cy) in panel coords. No clip
     * on the opposite edge -- overflow is allowed.
     */
    uint16_t radius;
    int16_t circle_cx;
    int16_t circle_cy;
} ta_shape_t2b_t;

/* Integer sqrt for circle chords (no libm).
 * Arguments:
 *   n: in, uint32_t n
 * Returns: unsigned. */
unsigned ta_t2b_isqrt(uint32_t n);

/*
 * Child origin x relative to shape exterior at panel (ex,ey).
 * abs_y is the panel y of the child's top edge.

 * Arguments:
 *   t2b: in, const ta_shape_t2b_t *t2b
 *   ex: in, int ex
 *   abs_y: in, int abs_y
 *   child_w: in, int child_w
 * Returns: int. */
int ta_t2b_child_ox(const ta_shape_t2b_t *t2b, int ex, int abs_y, int child_w);

/* w = max child w; h = sum child h + kernings. Children may be BitMap or L2R.
 * Arguments:
 *   t2b: inout, ta_shape_t2b_t *t2b
 * Returns: int. */
int ta_shape_t2b_compute_size(ta_shape_t2b_t *t2b);

#ifdef __cplusplus
}
#endif
#endif
