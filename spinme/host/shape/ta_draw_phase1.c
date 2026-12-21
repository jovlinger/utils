#include "ta_draw_phase1.h"

#include "ta_shape_draw.h"
#include "ta_shape_l2r.h"
#include "ta_shape_recolor.h"
#include "ta_shape_swap.h"
#include "ta_shape_t2b.h"
#include "ta_viewport.h"

#include <string.h>

/* bake_viewport -- Bake viewport.
 * Arguments:
 *   vp: inout, ta_shape_viewport_t *vp
 *   ex: in, int ex
 *   ey: in, int ey
 *   base: in, const ta_shape_bitmap_t *base
 *   base_x: in, int base_x
 *   base_y: in, int base_y
 * Returns: int. */
static int bake_viewport(ta_shape_viewport_t *vp, int ex, int ey,
                         const ta_shape_bitmap_t *base, int base_x,
                         int base_y);
/* bake_recolor -- Bake recolor.
 * Arguments:
 *   rc: inout, ta_shape_recolor_t *rc
 *   ex: in, int ex
 *   ey: in, int ey
 *   base: in, const ta_shape_bitmap_t *base
 *   base_x: in, int base_x
 *   base_y: in, int base_y
 * Returns: int. */
static int bake_recolor(ta_shape_recolor_t *rc, int ex, int ey,
                        const ta_shape_bitmap_t *base, int base_x,
                        int base_y);

/* ta_draw_blit_bitmap -- Ta draw blit bitmap.
 * Arguments:
 *   dst: inout, ta_pack66_t *dst
 *   dst_w: in, uint16_t dst_w
 *   dst_h: in, uint16_t dst_h
 *   ox: in, int ox
 *   oy: in, int oy
 *   src: in, const ta_shape_bitmap_t *src
 * Returns: nothing. */
void ta_draw_blit_bitmap(ta_pack66_t *dst, uint16_t dst_w, uint16_t dst_h,
                         int ox, int oy, const ta_shape_bitmap_t *src) {
    uint16_t y;
    uint16_t x;

    if (dst == NULL || src == NULL || src->pixels == NULL) {
        return;
    }
    for (y = 0; y < src->h; y++) {
        int dy = oy + (int)y;
        if (dy < 0 || dy >= (int)dst_h) {
            continue;
        }
        for (x = 0; x < src->w; x++) {
            int dx = ox + (int)x;
            size_t di;
            ta_pack66_t px;
            uint8_t a;

            if (dx < 0 || dx >= (int)dst_w) {
                continue;
            }
            px = src->pixels[(size_t)y * src->w + x];
            di = (size_t)dy * dst_w + (size_t)dx;
            /* Same ta_sd_blend for every pixmap: 0/25/50/100% a2. */
            a = (uint8_t)((px >> TA_PACK66_A2_SHIFT) & 3u);
            (void)a;
            dst[di] = ta_sd_blend(dst[di], px);
        }
    }
}

/* Copy the base crop that sits under exterior (ex,ey,w,h) into dst.
 * Album art is always opaque (a2=3); not a special blend case.
 * Arguments:
 *   dst: inout, ta_pack66_t *dst
 *   w: in, uint16_t w
 *   h: in, uint16_t h
 *   ex: in, int ex
 *   ey: in, int ey
 *   base: in, const ta_shape_bitmap_t *base
 *   base_x: in, int base_x
 *   base_y: in, int base_y
 * Returns: nothing. */
static void blit_base_crop(ta_pack66_t *dst, uint16_t w, uint16_t h, int ex,
                           int ey, const ta_shape_bitmap_t *base, int base_x,
                           int base_y) {
    uint16_t y;
    uint16_t x;

    if (base == NULL || base->pixels == NULL) {
        return;
    }
    for (y = 0; y < h; y++) {
        int sy = ey + (int)y - base_y;
        if (sy < 0 || sy >= (int)base->h) {
            continue;
        }
        for (x = 0; x < w; x++) {
            int sx = ex + (int)x - base_x;
            ta_pack66_t p;
            uint8_t r, g, b, a;

            if (sx < 0 || sx >= (int)base->w) {
                continue;
            }
            p = base->pixels[(size_t)sy * base->w + (size_t)sx];
            ta_unpack66(p, &r, &g, &b, &a);
            (void)a;
            /* ta_pack66_rgba -- Ta pack66 rgba.
             * Arguments:
             *   r: in, r
             *   g: in, g
             *   b: in, b
             * Returns: dst[(size_t)y * w + x] =. */
            dst[(size_t)y * w + x] = ta_pack66_rgba(r, g, b, 3);
        }
    }
}

/* Clear, base crop (optional), under (optional), then children L->R.
 * Arguments:
 *   l2r: inout, ta_shape_l2r_t *l2r
 *   under: in, const ta_shape_bitmap_t *under
 *   ex: in, int ex
 *   ey: in, int ey
 *   base: in, const ta_shape_bitmap_t *base
 *   base_x: in, int base_x
 *   base_y: in, int base_y
 * Returns: int. */
static int rebuild_l2r(ta_shape_l2r_t *l2r, const ta_shape_bitmap_t *under,
                       int ex, int ey, const ta_shape_bitmap_t *base,
                       int base_x, int base_y) {
    size_t wi;
        int ox = 0;
    size_t item = 0;

    if (l2r->pixels == NULL || l2r->w == 0 || l2r->h == 0) {
        return -1;
    }
    memset(l2r->pixels, 0, (size_t)l2r->w * (size_t)l2r->h * sizeof(ta_pack66_t));
    if (base != NULL) {
        blit_base_crop(l2r->pixels, l2r->w, l2r->h, ex, ey, base, base_x,
                       base_y);
    }
    if (under != NULL) {
        ta_draw_blit_bitmap(l2r->pixels, l2r->w, l2r->h, 0, 0, under);
    }
    if (l2r->pack == NULL) {
        return 0;
    }
    wi = 0;
    for (;;) {
        size_t got;
        size_t i;

        got = ta_count_shapepack_word_slots(l2r->pack[wi]);
        for (i = 0; i < got; i++) {
            ta_shape_bitmap_t *ch;
            int kern = 0;

            if (ta_get_shapepack_word_index(l2r->pack[wi], (unsigned)i) == 0) {
                continue;
            }
            ch = ta_shape_table_get(ta_get_shapepack_word_index(l2r->pack[wi], (unsigned)i));
            if (ch == NULL || ch->tag != TA_SHAPE_TAG_BITMAP) {
                return -1;
            }
            ta_draw_blit_bitmap(l2r->pixels, l2r->w, l2r->h, ox, 0, ch);
            ox += (int)ch->w;
            if (l2r->kernings != NULL && item < l2r->n_items) {
                kern = (int)l2r->kernings[item];
            }
            ox += kern;
            item++;
        }
        /* End when the last index in this word is 0. */
        if (ta_shapepack_word_ends(l2r->pack[wi])) {
            break;
        }
        wi++;
    }
    return 0;
}

/* Bake dirty L2R children of a T2B (transparent paper).
 * Arguments:
 *   t2b: inout, ta_shape_t2b_t *t2b
 * Returns: int. */
static int bake_t2b_children(ta_shape_t2b_t *t2b) {
    size_t wi;

    if (t2b == NULL || t2b->pack == NULL) {
        return -1;
    }
    wi = 0;
    for (;;) {
        size_t got = ta_count_shapepack_word_slots(t2b->pack[wi]);
        size_t i;

        for (i = 0; i < got; i++) {
            ta_shape_bitmap_t *ch;

            if (ta_get_shapepack_word_index(t2b->pack[wi], (unsigned)i) == 0) {
                continue;
            }
            ch = ta_shape_table_get(ta_get_shapepack_word_index(t2b->pack[wi], (unsigned)i));
            if (ch == NULL) {
                return -1;
            }
            if (ch->tag == TA_SHAPE_TAG_L2R && ch->dirty) {
                if (rebuild_l2r((ta_shape_l2r_t *)(void *)ch, NULL, 0, 0, NULL,
                                0, 0) != 0) {
                    return -1;
                }
                ch->dirty = 0;
            }
        }
        /* End when the last index in this word is 0. */
        if (ta_shapepack_word_ends(t2b->pack[wi])) {
            break;
        }
        wi++;
    }
    return 0;
}

/* Clear, optional base crop, then children top->bottom with H justify.
 * Arguments:
 *   t2b: inout, ta_shape_t2b_t *t2b
 *   ex: in, int ex
 *   ey: in, int ey
 *   base: in, const ta_shape_bitmap_t *base
 *   base_x: in, int base_x
 *   base_y: in, int base_y
 * Returns: int. */
static int rebuild_t2b(ta_shape_t2b_t *t2b, int ex, int ey,
                       const ta_shape_bitmap_t *base, int base_x, int base_y) {
    size_t wi;
        int oy = 0;
    size_t item = 0;

    if (t2b->pixels == NULL || t2b->w == 0 || t2b->h == 0) {
        return -1;
    }
    if (bake_t2b_children(t2b) != 0) {
        return -1;
    }
    memset(t2b->pixels, 0, (size_t)t2b->w * (size_t)t2b->h * sizeof(ta_pack66_t));
    if (base != NULL) {
        blit_base_crop(t2b->pixels, t2b->w, t2b->h, ex, ey, base, base_x,
                       base_y);
    }
    if (t2b->pack == NULL) {
        return 0;
    }
    wi = 0;
    for (;;) {
        size_t got;
        size_t i;

        got = ta_count_shapepack_word_slots(t2b->pack[wi]);
        for (i = 0; i < got; i++) {
            ta_shape_bitmap_t *ch;
            int kern = 0;
            int ox;
            int cw;
            int chh;
            ta_shape_bitmap_t as_bm;

            if (ta_get_shapepack_word_index(t2b->pack[wi], (unsigned)i) == 0) {
                continue;
            }
            ch = ta_shape_table_get(ta_get_shapepack_word_index(t2b->pack[wi], (unsigned)i));
            if (ch == NULL || ch->pixels == NULL) {
                return -1;
            }
            if (ch->tag == TA_SHAPE_TAG_L2R) {
                ta_shape_l2r_t *l2r = (ta_shape_l2r_t *)(void *)ch;

                cw = (int)l2r->w;
                chh = (int)l2r->h;
                as_bm.tag = TA_SHAPE_TAG_BITMAP;
                as_bm.w = l2r->w;
                as_bm.h = l2r->h;
                as_bm.pixels = l2r->pixels;
            } else if (ch->tag == TA_SHAPE_TAG_BITMAP) {
                cw = (int)ch->w;
                chh = (int)ch->h;
                as_bm = *ch;
            } else {
                return -1;
            }
            ox = ta_t2b_child_ox(t2b, ex, ey + oy, cw);
            ta_draw_blit_bitmap(t2b->pixels, t2b->w, t2b->h, ox, oy, &as_bm);
            oy += chh;
            if (t2b->kernings != NULL && item < t2b->n_items) {
                kern = (int)t2b->kernings[item];
            }
            oy += kern;
            item++;
        }
        /* End when the last index in this word is 0. */
        if (ta_shapepack_word_ends(t2b->pack[wi])) {
            break;
        }
        wi++;
    }
    return 0;
}

/* Bake a generation child (L2R / Viewport / Recolor) before a parent reads it.
 * Arguments:
 *   child: inout, ta_shape_bitmap_t *child
 *   ex: in, int ex
 *   ey: in, int ey
 *   base: in, const ta_shape_bitmap_t *base
 *   base_x: in, int base_x
 *   base_y: in, int base_y
 * Returns: int. */
static int bake_gen_child(ta_shape_bitmap_t *child, int ex, int ey,
                          const ta_shape_bitmap_t *base, int base_x,
                          int base_y) {
    if (child == NULL) {
        return -1;
    }
    if (child->tag == TA_SHAPE_TAG_BITMAP) {
        return 0;
    }
    if (child->tag == TA_SHAPE_TAG_L2R) {
        if (!child->dirty) {
            return 0;
        }
        /* Transparent paper; parent (viewport) supplies the base crop. */
        if (rebuild_l2r((ta_shape_l2r_t *)(void *)child, NULL, 0, 0, NULL, 0,
                        0) != 0) {
            return -1;
        }
        child->dirty = 0;
        return 0;
    }
    if (child->tag == TA_SHAPE_TAG_VIEWPORT) {
        if (!child->dirty) {
            return 0;
        }
        if (bake_viewport((ta_shape_viewport_t *)(void *)child, ex, ey, base,
                          base_x, base_y) != 0) {
            return -1;
        }
        child->dirty = 0;
        return 0;
    }
    if (child->tag == TA_SHAPE_TAG_RECOLOR) {
        if (!child->dirty) {
            return 0;
        }
        if (bake_recolor((ta_shape_recolor_t *)(void *)child, ex, ey, base,
                         base_x, base_y) != 0) {
            return -1;
        }
        child->dirty = 0;
        return 0;
    }
    return -1;
}

/* Recolor: bake child, then remap exact from RGB -> to RGB (a2 unchanged).
 * Arguments:
 *   rc: inout, ta_shape_recolor_t *rc
 *   ex: in, int ex
 *   ey: in, int ey
 *   base: in, const ta_shape_bitmap_t *base
 *   base_x: in, int base_x
 *   base_y: in, int base_y
 * Returns: int. */
static int bake_recolor(ta_shape_recolor_t *rc, int ex, int ey,
                        const ta_shape_bitmap_t *base, int base_x,
                        int base_y) {
    ta_shape_bitmap_t *child;

    if (rc == NULL || rc->pixels == NULL) {
        return -1;
    }
    child = ta_shape_table_get(rc->child_idx);
    if (bake_gen_child(child, ex, ey, base, base_x, base_y) != 0) {
        return -1;
    }
    return ta_shape_recolor_bake(rc);
}

/* Viewport: window = base crop + child at -ox (+ wrapped copy).
 * Arguments:
 *   vp: inout, ta_shape_viewport_t *vp
 *   ex: in, int ex
 *   ey: in, int ey
 *   base: in, const ta_shape_bitmap_t *base
 *   base_x: in, int base_x
 *   base_y: in, int base_y
 * Returns: int. */
static int bake_viewport(ta_shape_viewport_t *vp, int ex, int ey,
                         const ta_shape_bitmap_t *base, int base_x,
                         int base_y) {
    ta_shape_bitmap_t *child;
    int ox;

    if (vp->pixels == NULL || vp->w == 0 || vp->h == 0) {
        return -1;
    }
    child = ta_shape_table_get(vp->child_idx);
    if (bake_gen_child(child, ex, ey, base, base_x, base_y) != 0) {
        return -1;
    }
    memset(vp->pixels, 0, (size_t)vp->w * (size_t)vp->h * sizeof(ta_pack66_t));
    blit_base_crop(vp->pixels, vp->w, vp->h, ex, ey, base, base_x, base_y);
    if (child == NULL || child->pixels == NULL) {
        return 0;
    }
    ox = (int)vp->ox;
    if (child->w > vp->w) {
        int period = (int)child->w + TA_PHASE1_SCROLL_GAP;
        ox %= period;
        if (ox < 0) {
            ox += period;
        }
        ta_draw_blit_bitmap(vp->pixels, vp->w, vp->h, -ox, -(int)vp->oy, child);
        ta_draw_blit_bitmap(vp->pixels, vp->w, vp->h, period - ox,
                            -(int)vp->oy, child);
    } else {
        ta_draw_blit_bitmap(vp->pixels, vp->w, vp->h, 0, -(int)vp->oy, child);
    }
    return 0;
}

/* ta_draw_phase1 -- Ta draw phase1.
 * Arguments:
 *   scene: inout, ta_draw_scene_t *scene
 *   opts: in, const ta_phase1_opts_t *opts
 * Returns: int. */
int ta_draw_phase1(ta_draw_scene_t *scene, const ta_phase1_opts_t *opts) {
    size_t i;
    ta_shape_bitmap_t *under = NULL;
    ta_shape_bitmap_t *base = NULL;
    unsigned base_idx = 0;
    int base_x = 0;
    int base_y = 0;
    int viewport_no_base = 0;

    if (scene == NULL) {
        return -1;
    }
    if (opts != NULL) {
        if (opts->under_shape_idx != 0) {
            under = ta_shape_table_get(opts->under_shape_idx);
        }
        base_idx = opts->base_shape_idx;
        if (base_idx != 0) {
            base = ta_shape_table_get(base_idx);
            base_x = opts->base_x;
            base_y = opts->base_y;
        }
        viewport_no_base = opts->viewport_no_base;
    }
    /* Farthest (0) -> nearest (n-1). */
    for (i = 0; i < scene->n_uilo; i++) {
        ta_uilayout_t w = scene->uilo[i];
        unsigned sidx = ta_uilo_shape(w);
        ta_shape_bitmap_t *hdr = ta_shape_table_get(sidx);
        const ta_shape_bitmap_t *vp_base;

        if (hdr == NULL || !hdr->dirty) {
            continue;
        }
        if (hdr->tag == TA_SHAPE_TAG_BITMAP) {
            /* Already has pixels; nothing to bake. */
            continue;
        }
        if (hdr->tag == TA_SHAPE_TAG_L2R) {
            if (rebuild_l2r((ta_shape_l2r_t *)(void *)hdr, under, ta_uilo_x(w),
                            ta_uilo_y(w), sidx == base_idx ? NULL : base,
                            base_x, base_y) != 0) {
                return -1;
            }
            continue;
        }
        vp_base = viewport_no_base ? NULL : base;
        if (hdr->tag == TA_SHAPE_TAG_VIEWPORT) {
            if (bake_viewport((ta_shape_viewport_t *)(void *)hdr, ta_uilo_x(w),
                              ta_uilo_y(w), vp_base, base_x, base_y) != 0) {
                return -1;
            }
            continue;
        }
        if (hdr->tag == TA_SHAPE_TAG_RECOLOR) {
            if (bake_recolor((ta_shape_recolor_t *)(void *)hdr, ta_uilo_x(w),
                             ta_uilo_y(w), vp_base, base_x, base_y) != 0) {
                return -1;
            }
            continue;
        }
        if (hdr->tag == TA_SHAPE_TAG_T2B) {
            if (rebuild_t2b((ta_shape_t2b_t *)(void *)hdr, ta_uilo_x(w),
                            ta_uilo_y(w), sidx == base_idx ? NULL : base,
                            base_x, base_y) != 0) {
                return -1;
            }
            continue;
        }
        if (hdr->tag == TA_SHAPE_TAG_SWAP) {
            /* Alias pixels to the active same-size child. */
            if (ta_shape_swap_bind((ta_shape_swap_t *)(void *)hdr) != 0) {
                return -1;
            }
        }
    }
    return 0;
}
