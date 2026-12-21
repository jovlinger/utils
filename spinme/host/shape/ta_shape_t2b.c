#include "ta_shape_t2b.h"

#include "ta_uilayout.h"

/* ta_t2b_isqrt -- Ta t2b isqrt.
 * Arguments:
 *   n: in, uint32_t n
 * Returns: unsigned. */
unsigned ta_t2b_isqrt(uint32_t n) {
    uint32_t x;
    uint32_t y;

    if (n <= 1u) {
        return (unsigned)n;
    }
    x = n;
    y = (x + 1u) / 2u;
    while (y < x) {
        x = y;
        y = (x + n / x) / 2u;
    }
    return (unsigned)x;
}

/* ta_t2b_child_ox -- Ta t2b child ox.
 * Arguments:
 *   t2b: in, const ta_shape_t2b_t *t2b
 *   ex: in, int ex
 *   abs_y: in, int abs_y
 *   child_w: in, int child_w
 * Returns: int. */
int ta_t2b_child_ox(const ta_shape_t2b_t *t2b, int ex, int abs_y, int child_w) {
    int dy;
    int half;
    int edge;
    uint32_t r2;
    uint32_t d2;

    if (t2b == NULL || child_w < 0) {
        return 0;
    }
    if (t2b->justify == TA_T2B_JUSTIFY_CENTER) {
        return ((int)t2b->w - child_w) / 2;
    }
    if (t2b->radius == 0) {
        if (t2b->justify == TA_T2B_JUSTIFY_RIGHT) {
            return (int)t2b->w - child_w;
        }
        return 0; /* LEFT */
    }
    dy = abs_y - (int)t2b->circle_cy;
    if (dy < 0) {
        dy = -dy;
    }
    if (dy >= (int)t2b->radius) {
        half = 0;
    } else {
        r2 = (uint32_t)t2b->radius * (uint32_t)t2b->radius;
        d2 = (uint32_t)dy * (uint32_t)dy;
        half = (int)ta_t2b_isqrt(r2 - d2);
    }
    if (t2b->justify == TA_T2B_JUSTIFY_RIGHT) {
        edge = (int)t2b->circle_cx + half;
        return edge - child_w - ex;
    }
    /* LEFT: top-left on circle left edge. */
    edge = (int)t2b->circle_cx - half;
    return edge - ex;
}

/* ta_shape_t2b_compute_size -- Ta shape t2b compute size.
 * Arguments:
 *   t2b: inout, ta_shape_t2b_t *t2b
 * Returns: int. */
int ta_shape_t2b_compute_size(ta_shape_t2b_t *t2b) {
    size_t wi;
        int wmax = 0;
    int hsum = 0;
    size_t item = 0;

    if (t2b == NULL || t2b->pack == NULL) {
        return -1;
    }
    wi = 0;
    for (;;) {
        size_t got = ta_count_shapepack_word_slots(t2b->pack[wi]);
        size_t i;

        for (i = 0; i < got; i++) {
            ta_shape_bitmap_t *ch;
            int kern = 0;
            int cw;
            int chh;

            if (ta_get_shapepack_word_index(t2b->pack[wi], (unsigned)i) == 0) {
                continue;
            }
            ch = ta_shape_table_get(ta_get_shapepack_word_index(t2b->pack[wi], (unsigned)i));
            if (ch == NULL) {
                return -1;
            }
            if (ch->tag == TA_SHAPE_TAG_L2R) {
                ta_shape_l2r_t *l2r = (ta_shape_l2r_t *)(void *)ch;

                cw = (int)l2r->w;
                chh = (int)l2r->h;
            } else if (ch->tag == TA_SHAPE_TAG_BITMAP) {
                cw = (int)ch->w;
                chh = (int)ch->h;
            } else {
                return -1;
            }
            if (cw > wmax) {
                wmax = cw;
            }
            hsum += chh;
            if (t2b->kernings != NULL && item < t2b->n_items) {
                kern = (int)t2b->kernings[item];
            }
            hsum += kern;
            item++;
        }
        /* End when the last index in this word is 0. */
        if (ta_shapepack_word_ends(t2b->pack[wi])) {
            break;
        }
        wi++;
    }
    t2b->w = (uint16_t)(wmax < 0 ? 0 : wmax);
    t2b->h = (uint16_t)(hsum < 0 ? 0 : hsum);
    return 0;
}
