/* C library basic dispatch entry points.
 *
 * Thin wrappers: invoke generated Shape_*_dispatch switches (union of
 * ContentShape bake tags and XYShape paint 2b). ContentShape classes and
 * the XYShape class are listed separately when the switches are generated,
 * so the content switches have no case for XYShape.
 *
 * ir_shape_get looks up the 10-bit table set by ir_shape_table_set
 * (NULL table => every lookup is NULL; dirty recurse treats that as 0).
 * Python twins: shape_table_get and shape_table_set.
 */

#include "ta_shape_dispatch.h"
#include "ir_pack66.h"

#include <stddef.h>
#include <string.h>

#define IR_SLOT_MAX 1024u

static void **g_ir_slots;

void ir_shape_table_set(void **slots)
{
    g_ir_slots = slots;
}

void *ir_shape_get(unsigned idx)
{
    if (g_ir_slots == 0 || idx >= IR_SLOT_MAX) {
        return 0;
    }
    return g_ir_slots[idx];
}

/* Older names, kept because existing tests refer to them. */
void ir_shape_table_bind(void **slots)
{
    ir_shape_table_set(slots);
}

void *ir_shape_at(unsigned idx)
{
    return ir_shape_get(idx);
}

void ta_shape_update(uint32_t time_millis)
{
    update_all(time_millis);
}

void ta_shape_draw(void)
{
    draw_all();
}

int ta_shape_dirty(void *self)
{
    return is_dirty(self);
}

void ta_shape_paint_local(void *self)
{
    Shape_paint_local_dispatch(self);
}

void ta_shape_paint_screen(void *self)
{
    XYShape_paint_screen_dispatch(self);
}

void ta_shape_clear_dirty(void *self)
{
    Shape_clear_dirty_dispatch(self);
}

void ta_shape_paint(void *xy_root)
{
    XYShape_paint_local_dispatch(xy_root);
    XYShape_paint_screen_dispatch(xy_root);
    XYShape_clear_dirty_dispatch(xy_root);
}

/* Shape structs as laid out by the generated *_methods.gen.c typedefs.
 * The trace reads tag and child indexes from these same fields.
 * Python twin: shapes/mem.py _children. */

typedef struct {
    uint8_t tag;
    uint8_t dirty;
} ir_mem_hdr_t;

typedef struct {
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels;
    const uint32_t *pack;
    const int8_t *kernings;
    size_t n_items;
} ir_mem_pack_shape_t;

typedef struct {
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels;
    unsigned child_idx;
} ir_mem_child_shape_t;

typedef struct {
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels;
    unsigned n;
    unsigned active;
    unsigned child_idx[8];
} ir_mem_swap_shape_t;

typedef struct {
    uint8_t tag;
    uint8_t dirty;
    int16_t x;
    int16_t y;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels;
    unsigned child_idx;
    uint8_t share_child_pixmap;
} ir_mem_xy_shape_t;

#define IR_ROOT_PACK_WORDS 16u

static uint32_t g_root_pack[IR_GC_ROOT_LIMIT][IR_ROOT_PACK_WORDS];
static unsigned g_root_pack_used[IR_GC_ROOT_LIMIT];

static void ir_pack_layout(uint32_t word, unsigned *bpi, unsigned *ipw)
{
    unsigned tag = (word >> 30) & 3u;

    if (tag == 3u) {
        *bpi = 10u;
        *ipw = 3u;
    } else if (tag == 2u) {
        *bpi = 7u;
        *ipw = 4u;
    } else if (tag == 1u) {
        *bpi = 6u;
        *ipw = 5u;
    } else {
        *bpi = 5u;
        *ipw = 6u;
    }
}

unsigned ir_shapepack_unpack(const uint32_t *pack, unsigned *out, unsigned cap)
{
    unsigned n = 0u;
    unsigned wi;

    if (pack == 0 || out == 0) {
        return 0u;
    }
    for (wi = 0u;; wi++) {
        unsigned bpi;
        unsigned ipw;
        unsigned slot;
        unsigned mask;
        unsigned last;
        uint32_t word = pack[wi];

        ir_pack_layout(word, &bpi, &ipw);
        mask = (1u << bpi) - 1u;
        for (slot = 0u; slot < ipw; slot++) {
            unsigned idx = (word >> (slot * bpi)) & mask;
            if (idx != 0u && n < cap) {
                out[n++] = idx;
            }
        }
        /* The list ends when the last index in this word is 0. */
        last = (word >> ((ipw - 1u) * bpi)) & mask;
        if (last == 0u) {
            break;
        }
    }
    return n;
}

int ir_bind_static_root_list(unsigned root_idx, const unsigned *idxs, unsigned n)
{
    unsigned i;
    unsigned wcount = 0u;

    if (root_idx == 0u || root_idx >= IR_GC_ROOT_LIMIT) {
        return -1;
    }
    if (n > 0u && idxs == 0) {
        return -1;
    }
    /* Three 10-bit indexes per word, tag 3 in the top bits. */
    i = 0u;
    while (i < n) {
        uint32_t word = 3u << 30;
        unsigned slot;

        if (wcount >= IR_ROOT_PACK_WORDS) {
            return -1;
        }
        for (slot = 0u; slot < 3u && i < n; slot++, i++) {
            if (idxs[i] > 0x3ffu) {
                return -1;
            }
            word |= (idxs[i] & 0x3ffu) << (slot * 10u);
        }
        g_root_pack[root_idx][wcount++] = word;
    }
    if (wcount >= IR_ROOT_PACK_WORDS) {
        return -1;
    }
    /* Terminator word: last index is 0. */
    g_root_pack[root_idx][wcount++] = 3u << 30;
    g_root_pack_used[root_idx] = 1u;
    return 0;
}

void ir_clear_static_root_lists(void)
{
    memset(g_root_pack_used, 0, sizeof(g_root_pack_used));
    memset(g_root_pack, 0, sizeof(g_root_pack));
}

static unsigned g_xy_found_n;
static uint8_t g_xy_seen[IR_SLOT_MAX];
static unsigned *g_xy_out;
static unsigned g_xy_cap;

static void ir_xy_visit(unsigned idx)
{
    void *shape;
    const ir_mem_hdr_t *hdr;
    unsigned k;

    if (idx == 0u || idx >= IR_SLOT_MAX || g_xy_seen[idx]) {
        return;
    }
    g_xy_seen[idx] = 1u;
    shape = ir_shape_get(idx);
    if (shape == 0) {
        return;
    }
    hdr = (const ir_mem_hdr_t *)shape;
    if (hdr->tag == 7u) {
        if (g_xy_found_n < IR_SLOT_MAX) {
            g_xy_found_n++;
        }
        if (g_xy_out != 0 && g_xy_found_n <= g_xy_cap) {
            g_xy_out[g_xy_found_n - 1u] = idx;
        }
    }
    if (hdr->tag == 2u || hdr->tag == 5u) {
        const ir_mem_pack_shape_t *p = (const ir_mem_pack_shape_t *)shape;
        unsigned wi;

        if (p->pack != 0) {
            for (wi = 0u;; wi++) {
                unsigned bpi;
                unsigned ipw;
                unsigned slot;
                unsigned mask;
                unsigned last;
                uint32_t word = p->pack[wi];

                ir_pack_layout(word, &bpi, &ipw);
                mask = (1u << bpi) - 1u;
                for (slot = 0u; slot < ipw; slot++) {
                    unsigned child = (word >> (slot * bpi)) & mask;
                    if (child != 0u) {
                        ir_xy_visit(child);
                    }
                }
                /* The list ends when the last index in this word is 0. */
                last = (word >> ((ipw - 1u) * bpi)) & mask;
                if (last == 0u) {
                    break;
                }
            }
        }
    } else if (hdr->tag == 3u || hdr->tag == 6u) {
        const ir_mem_child_shape_t *c = (const ir_mem_child_shape_t *)shape;
        ir_xy_visit(c->child_idx);
    } else if (hdr->tag == 7u) {
        const ir_mem_xy_shape_t *xy = (const ir_mem_xy_shape_t *)shape;
        ir_xy_visit(xy->child_idx);
    } else if (hdr->tag == 4u) {
        const ir_mem_swap_shape_t *sw = (const ir_mem_swap_shape_t *)shape;
        unsigned n = sw->n;
        if (n > 8u) {
            n = 8u;
        }
        for (k = 0u; k < n; k++) {
            ir_xy_visit(sw->child_idx[k]);
        }
    }
}

unsigned ir_collect_xy_roots(unsigned *out, unsigned cap)
{
    unsigned root;
    unsigned listed[16];
    unsigned nl;
    unsigned j;

    memset(g_xy_seen, 0, sizeof(g_xy_seen));
    g_xy_found_n = 0u;
    g_xy_out = out;
    g_xy_cap = cap;
    for (root = 1u; root < IR_GC_ROOT_LIMIT; root++) {
        if (g_root_pack_used[root]) {
            nl = ir_shapepack_unpack(g_root_pack[root], listed, 16u);
            for (j = 0u; j < nl; j++) {
                ir_xy_visit(listed[j]);
            }
        }
        ir_xy_visit(root);
    }
    g_xy_out = 0;
    if (g_xy_found_n > cap) {
        return cap;
    }
    return g_xy_found_n;
}
