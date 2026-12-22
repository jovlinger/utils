#include "ta_uilayout.h"

#include <string.h>

/* ta_pack66_a2_weight -- Ta pack66 a2 weight.
 * Arguments:
 *   a2: in, uint8_t a2
 * Returns: unsigned. */
unsigned ta_pack66_a2_weight(uint8_t a2) {
    if ((a2 & 3u) >= 3u) {
        return TA_PACK66_A2_WEIGHT_MAX;
    }
    return (unsigned)(a2 & 3u);
}

/* ta_pack66_a2_from_weight -- Ta pack66 a2 from weight.
 * Arguments:
 *   w4: in, unsigned w4
 * Returns: uint8_t. */
uint8_t ta_pack66_a2_from_weight(unsigned w4) {
    if (w4 == 0u) {
        return 0;
    }
    if (w4 == 1u) {
        return 1;
    }
    if (w4 == 2u) {
        return 2;
    }
    return 3; /* 3 or 4 quarters -> 100% */
}

/* ta_pack66_a2_from_u8 -- Ta pack66 a2 from u8.
 * Arguments:
 *   alpha8: in, uint8_t alpha8
 * Returns: uint8_t. */
uint8_t ta_pack66_a2_from_u8(uint8_t alpha8) {
    /* Nearest of 0 / 64 / 128 / 255 -> 0% / 25% / 50% / 100%. */
    if (alpha8 >= 192u) {
        return 3;
    }
    if (alpha8 >= 96u) {
        return 2;
    }
    if (alpha8 >= 32u) {
        return 1;
    }
    return 0;
}

/* ta_pack66_rgba -- Ta pack66 rgba.
 * Arguments:
 *   r6: in, uint8_t r6
 *   g6: in, uint8_t g6
 *   b6: in, uint8_t b6
 *   a2: in, uint8_t a2
 * Returns: ta_pack66_t. */
ta_pack66_t ta_pack66_rgba(uint8_t r6, uint8_t g6, uint8_t b6, uint8_t a2) {
    /* Exactly one hole: 0,0,0,a2=0. Nonzero RGB + a2=0 is clamped-additive. */
    if ((a2 & 0x3) == 0 && (r6 & 0x3f) == 0 && (g6 & 0x3f) == 0 &&
        (b6 & 0x3f) == 0) {
        return TA_PACK66_TRANSPARENT;
    }
    return ((ta_pack66_t)(r6 & 0x3f)) | ((ta_pack66_t)(g6 & 0x3f) << 8) |
           ((ta_pack66_t)(b6 & 0x3f) << 16) |
           ((ta_pack66_t)(a2 & 0x3) << TA_PACK66_A2_SHIFT);
}

/* ta_unpack66 -- Ta unpack66.
 * Arguments:
 *   px: in, ta_pack66_t px
 *   r6: inout, uint8_t *r6
 *   g6: inout, uint8_t *g6
 *   b6: inout, uint8_t *b6
 *   a2: inout, uint8_t *a2
 * Returns: nothing. */
void ta_unpack66(ta_pack66_t px, uint8_t *r6, uint8_t *g6, uint8_t *b6,
                 uint8_t *a2) {
    uint8_t a = (uint8_t)((px >> TA_PACK66_A2_SHIFT) & 0x3u);

    if (a == 0) {
        if (r6) {
            *r6 = 0;
        }
        if (g6) {
            *g6 = 0;
        }
        if (b6) {
            *b6 = 0;
        }
        if (a2) {
            *a2 = 0;
        }
        return;
    }
    if (r6) {
        *r6 = (uint8_t)(px & 0x3f);
    }
    if (g6) {
        *g6 = (uint8_t)((px >> 8) & 0x3f);
    }
    if (b6) {
        *b6 = (uint8_t)((px >> 16) & 0x3f);
    }
    if (a2) {
        *a2 = a;
    }
}

/* ta_uilo_make -- Ta uilo make.
 * Arguments:
 *   dirty: in, int dirty
 *   x: in, int x
 *   y: in, int y
 *   shape: in, unsigned shape
 * Returns: ta_uilayout_t. */
ta_uilayout_t ta_uilo_make(int dirty, int x, int y, unsigned shape) {
    ta_uilayout_t w = 0;

    if (dirty) {
        w |= 1u << TA_UILO_DIRTY_SHIFT;
    }
    w |= ((ta_uilayout_t)(x & (int)TA_UILO_FIELD_MASK)) << TA_UILO_X_SHIFT;
    w |= ((ta_uilayout_t)(y & (int)TA_UILO_FIELD_MASK)) << TA_UILO_Y_SHIFT;
    w |= ((ta_uilayout_t)(shape & TA_UILO_FIELD_MASK)) << TA_UILO_SHAPE_SHIFT;
    return w;
}

/* ta_uilo_dirty -- Ta uilo dirty.
 * Arguments:
 *   w: in, ta_uilayout_t w
 * Returns: int. */
int ta_uilo_dirty(ta_uilayout_t w) {
    return (int)((w >> TA_UILO_DIRTY_SHIFT) & 1u);
}

/* ta_uilo_x -- Ta uilo x.
 * Arguments:
 *   w: in, ta_uilayout_t w
 * Returns: int. */
int ta_uilo_x(ta_uilayout_t w) {
    return (int)((w >> TA_UILO_X_SHIFT) & TA_UILO_FIELD_MASK);
}

/* ta_uilo_y -- Ta uilo y.
 * Arguments:
 *   w: in, ta_uilayout_t w
 * Returns: int. */
int ta_uilo_y(ta_uilayout_t w) {
    return (int)((w >> TA_UILO_Y_SHIFT) & TA_UILO_FIELD_MASK);
}

/* ta_uilo_shape -- Ta uilo shape.
 * Arguments:
 *   w: in, ta_uilayout_t w
 * Returns: unsigned. */
unsigned ta_uilo_shape(ta_uilayout_t w) {
    return (unsigned)((w >> TA_UILO_SHAPE_SHIFT) & TA_UILO_FIELD_MASK);
}

/* ta_uilo_set_dirty -- Ta uilo set dirty.
 * Arguments:
 *   w: in, ta_uilayout_t w
 *   dirty: in, int dirty
 * Returns: ta_uilayout_t. */
ta_uilayout_t ta_uilo_set_dirty(ta_uilayout_t w, int dirty) {
    if (dirty) {
        return w | (1u << TA_UILO_DIRTY_SHIFT);
    }
    return w & ~(1u << TA_UILO_DIRTY_SHIFT);
}

/* The product table and the generated shape table are one table.
 * shape_table_set, shape_table_get, and shape_table_clear own the storage. */
#include "ta_shape_dispatch.h"

/* ta_shape_table_reset -- Ta shape table reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_shape_table_reset(void) {
    shape_table_clear();
}

/* ta_shape_table_set -- Ta shape table set.
 * Arguments:
 *   idx: in, unsigned idx
 *   shape: inout, ta_shape_bitmap_t *shape
 * Returns: int. */
int ta_shape_table_set(unsigned idx, ta_shape_bitmap_t *shape) {
    if (idx >= TA_SHAPE_MAX) {
        return -1;
    }
    shape_table_set(idx, (Shape *)(void *)shape);
    return 0;
}

/* ta_shape_table_get -- Ta shape table get.
 * Arguments:
 *   idx: in, unsigned idx
 * Returns: ta_shape_bitmap_t *. */
ta_shape_bitmap_t *ta_shape_table_get(unsigned idx) {
    if (idx >= TA_SHAPE_MAX) {
        return NULL;
    }
    return (ta_shape_bitmap_t *)shape_table_get(idx);
}
