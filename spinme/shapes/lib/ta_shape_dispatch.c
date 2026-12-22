/* C library for the shape table and packed shape lists.
 *
 * update_all, draw_all, and is_dirty are generated in
 * shapes/generated/dispatch.gen.c.
 * Python twins: shape_table_set, shape_table_get, shape_table_clear,
 * shapepack_foldl, shapepack_get, and shapepack_set.
 */

#include "ta_shape_dispatch.h"
#include <stddef.h>
#include <string.h>

#if defined(SPINME_TA_DEVICE)
#include "esp_heap_caps.h"
#endif

#define IR_SLOT_MAX 1024u

/* The 10-bit shape table: 1024 pointers to shapes.
 * On the device the table is allocated once in PSRAM. The ESP32-S3 cache
 * maps that PSRAM into the address space the CPU reads, so the code uses
 * the pointers as ordinary memory.
 * On the host the table is a static array. */
#if defined(SPINME_TA_DEVICE)
static Shape **shapes;

/* Return the PSRAM shape table, allocating it on the first call.
 * Arguments: none.
 * Returns: pointer to 1024 shape pointers in PSRAM, or NULL if allocation failed. */
static Shape **shape_table_storage(void)
{
    if (shapes == 0) {
        shapes = (Shape **)heap_caps_calloc(
            IR_SLOT_MAX, sizeof(Shape *), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    }
    return shapes;
}
#else
static Shape *shapes_storage[IR_SLOT_MAX];
static Shape **shapes = shapes_storage;

/* Return the host shape table.
 * Arguments: none.
 * Returns: pointer to the 1024 static shape pointers. */
static Shape **shape_table_storage(void)
{
    return shapes;
}
#endif

/* Store one shape at one index of the shape table.
 * Arguments:
 *   idx: in, table index, 0..1023
 *   shape: in, shape to store, or NULL to empty the entry
 * Returns: nothing. An index outside 0..1023 is ignored. */
void shape_table_set(unsigned idx, Shape *shape)
{
    Shape **table = shape_table_storage();

    if (table == 0 || idx >= IR_SLOT_MAX) {
        return;
    }
    table[idx] = shape;
}

/* Read the shape stored at one index of the shape table.
 * Arguments:
 *   idx: in, table index
 * Returns: the shape at idx, or NULL if idx is outside 0..1023 or the entry is empty. */
Shape *shape_table_get(unsigned idx)
{
    Shape **table = shape_table_storage();

    if (table == 0 || idx >= IR_SLOT_MAX) {
        return 0;
    }
    return table[idx];
}

/* Empty every entry of the shape table.
 * Arguments: none.
 * Returns: nothing. The table keeps 1024 entries. */
void shape_table_clear(void)
{
    Shape **table = shape_table_storage();
    unsigned idx;

    if (table == 0) {
        return;
    }
    for (idx = 0u; idx < IR_SLOT_MAX; idx++) {
        table[idx] = 0;
    }
}

/* Fold left over the shapes stored in the shape table.
 * Arguments:
 *   fun: in, callback fun(acc, shape) returning the next accumulator
 *   acc: inout, accumulator passed to the first call
 * Returns: the accumulator after the last occupied slot. */
void *shape_table_foldl(shapepack_fold_fn fun, void *acc)
{
    unsigned idx;

    if (fun == 0) {
        return acc;
    }
    for (idx = 0u; idx < IR_SLOT_MAX; idx++) {
        Shape *shape = shape_table_get(idx);
        if (shape != 0) {
            acc = fun(acc, shape);
        }
    }
    return acc;
}

/* Bake the local pixmap of one shape. Paint phase 2a leaves the shape dirty.
 * Arguments:
 *   self: in, shape to bake
 * Returns: nothing. */
void ta_shape_paint_local(Shape *self)
{
    Shape_paint_local_dispatch(self);
}

/* Write one XYShape to the screen. Paint phase 2b.
 * Arguments:
 *   self: in, XYShape to write to the screen
 * Returns: nothing. */
void ta_shape_paint_screen(Shape *self)
{
    XYShape_paint_screen_dispatch(self);
}

/* Clear the dirty field of one shape and of the children it contains.
 * Arguments:
 *   self: inout, shape whose dirty field is set to 0
 * Returns: nothing. */
void ta_shape_clear_dirty(Shape *self)
{
    Shape_clear_dirty_dispatch(self);
}

/* Paint one XYShape root: local bake, screen write, then clear dirty.
 * Arguments:
 *   xy_root: inout, XYShape root to paint
 * Returns: nothing. */
void ta_shape_paint(Shape *xy_root)
{
    XYShape_paint_local_dispatch(xy_root);
    XYShape_paint_screen_dispatch(xy_root);
    XYShape_clear_dirty_dispatch(xy_root);
}

/* The trace reads tag and child indexes through the struct definitions
 * in ta_shape_dispatch.h, the same definitions that the Python shape
 * classes read. L2RShape_struct and T2BShape_struct share the pack
 * prefix. ViewportShape_struct and RecolorShape_struct share the
 * child_idx prefix.
 * Python twin: shapes/mem.py. */

#define IR_ROOT_PACK_WORDS 16u

static uint32_t g_root_pack[IR_GC_ROOT_LIMIT][IR_ROOT_PACK_WORDS];
static unsigned g_root_pack_used[IR_GC_ROOT_LIMIT];

/* Read how one packed word divides its low 30 bits into shape indexes.
 * Arguments:
 *   word: in, packed word; its top 2 bits choose the index width
 *   bpi: out, bits per index
 *   ipw: out, indexes per word
 * Returns: nothing. */
static void ir_decode_pointerpacking(uint32_t word, unsigned *bpi, unsigned *ipw)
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

/* Tell whether a packed word ends the shape list.
 * The list ends when the last index in this word is 0.
 * Arguments:
 *   word: in, packed word
 * Returns: 1 if the last index in the word is 0, otherwise 0. */
static int ir_word_ends_pack(uint32_t word)
{
    unsigned bpi;
    unsigned ipw;
    unsigned last;

    ir_decode_pointerpacking(word, &bpi, &ipw);
    last = (word >> ((ipw - 1u) * bpi)) & ((1u << bpi) - 1u);
    return last == 0u;
}

/* Fold left over the shapes named by a packed shape list.
 * The list stays packed. Each nonzero index is looked up in the shape table.
 * Arguments:
 *   pack: in, packed shape list
 *   fun: in, callback fun(acc, shape) that returns the next accumulator
 *   acc: in, initial accumulator
 * Returns: the accumulator after the last shape in the list. */
void *shapepack_foldl(const uint32_t *pack, shapepack_fold_fn fun, void *acc)
{
    unsigned wi;

    if (pack == 0 || fun == 0) {
        return acc;
    }
    for (wi = 0u;; wi++) {
        unsigned bpi;
        unsigned ipw;
        unsigned slot;
        unsigned mask;
        uint32_t word = pack[wi];

        ir_decode_pointerpacking(word, &bpi, &ipw);
        mask = (1u << bpi) - 1u;
        for (slot = 0u; slot < ipw; slot++) {
            unsigned idx = (word >> (slot * bpi)) & mask;
            if (idx != 0u) {
                acc = fun(acc, shape_table_get(idx));
            }
        }
        if (ir_word_ends_pack(word)) {
            break;
        }
    }
    return acc;
}

/* Read the shape index at one position of a packed shape list.
 * Arguments:
 *   pack: in, packed shape list
 *   i: in, position among the nonzero indexes, starting at 0
 * Returns: the shape index at position i, or 0 if i is past the end.
 * The walk reads packed words from the start, so the cost is O(n). */
unsigned shapepack_get(const uint32_t *pack, unsigned i)
{
    unsigned wi;
    unsigned seen = 0u;

    if (pack == 0) {
        return 0u;
    }
    for (wi = 0u;; wi++) {
        unsigned bpi;
        unsigned ipw;
        unsigned slot;
        unsigned mask;
        uint32_t word = pack[wi];

        ir_decode_pointerpacking(word, &bpi, &ipw);
        mask = (1u << bpi) - 1u;
        for (slot = 0u; slot < ipw; slot++) {
            unsigned idx = (word >> (slot * bpi)) & mask;
            if (idx != 0u) {
                if (seen == i) {
                    return idx;
                }
                seen++;
            }
        }
        if (ir_word_ends_pack(word)) {
            break;
        }
    }
    return 0u;
}

/* Count the nonzero shape indexes in a packed shape list.
 * Arguments:
 *   pack: in, packed shape list
 * Returns: number of nonzero indexes before the end of the list. */
static unsigned ir_count_pack_indexes(const uint32_t *pack)
{
    unsigned n = 0u;
    unsigned i;

    for (i = 0u;; i++) {
        if (shapepack_get(pack, i) == 0u) {
            break;
        }
        n++;
    }
    return n;
}

/* Replace the shape index at one position of a packed shape list.
 * Arguments:
 *   pack: inout, packed shape list
 *   cap: in, number of words available in pack
 *   i: in, position among the nonzero indexes, starting at 0
 *   idx: in, replacement shape index, 1..1023
 * Returns: 0 on success, -1 if the position or index is invalid or the
 * rewritten list does not fit in cap words.
 * If idx fits the bit width of the word that holds position i, only those
 * bits change. Otherwise every word is rewritten with three 10-bit indexes.
 * The list is owned by one actor during the rewrite. */
int shapepack_set(uint32_t *pack, unsigned cap, unsigned i, unsigned idx)
{
    unsigned wi;
    unsigned seen = 0u;
    unsigned n;
    unsigned out_words;
    unsigned k;
    uint32_t copy[256];

    if (pack == 0 || idx == 0u || idx > 0x3ffu || cap == 0u || cap > 256u) {
        return -1;
    }
    for (wi = 0u;; wi++) {
        unsigned bpi;
        unsigned ipw;
        unsigned slot;
        unsigned mask;
        uint32_t word = pack[wi];

        ir_decode_pointerpacking(word, &bpi, &ipw);
        mask = (1u << bpi) - 1u;
        for (slot = 0u; slot < ipw; slot++) {
            unsigned cur = (word >> (slot * bpi)) & mask;
            if (cur != 0u) {
                if (seen == i) {
                    if (idx <= mask) {
                        word &= ~(mask << (slot * bpi));
                        word |= (idx & mask) << (slot * bpi);
                        pack[wi] = word;
                        return 0;
                    }
                    break;
                }
                seen++;
            }
        }
        if (seen > i && idx > mask) {
            break;
        }
        if (ir_word_ends_pack(word)) {
            if (seen <= i) {
                return -1;
            }
            break;
        }
    }

    /* The new index does not fit the current width. Rewrite as 10-bit indexes. */
    n = ir_count_pack_indexes(pack);
    if (i >= n) {
        return -1;
    }
    out_words = (n + 2u) / 3u + 1u;
    if (out_words > cap || out_words > 256u) {
        return -1;
    }
    memset(copy, 0, sizeof(copy));
    for (k = 0u; k < n; k++) {
        unsigned value = (k == i) ? idx : shapepack_get(pack, k);
        unsigned word_i = k / 3u;
        unsigned slot = k % 3u;
        copy[word_i] |= 3u << 30;
        copy[word_i] |= (value & 0x3ffu) << (slot * 10u);
    }
    copy[out_words - 1u] = 3u << 30;
    for (k = 0u; k < out_words - 1u; k++) {
        copy[k] |= 3u << 30;
    }
    memcpy(pack, copy, out_words * sizeof(uint32_t));
    return 0;
}

/* Store shape indexes as a packed list on one static root.
 * Arguments:
 *   root_idx: in, static root index, 1..63
 *   idxs: in, shape indexes to pack
 *   n: in, number of indexes in idxs
 * Returns: 0 on success, -1 if root_idx or an index is invalid or the list is too long. */
int ir_set_static_root_list(unsigned root_idx, const unsigned *idxs, unsigned n)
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

/* Drop every packed list attached to a static root.
 * Arguments: none.
 * Returns: nothing. */
void ir_clear_static_root_lists(void)
{
    memset(g_root_pack_used, 0, sizeof(g_root_pack_used));
    memset(g_root_pack, 0, sizeof(g_root_pack));
}

static uint8_t g_xy_seen[IR_SLOT_MAX];
static shapepack_fold_fn g_xy_fun;
static void *g_xy_acc;

/* ir_visit_xy -- Ir visit xy.
 * Arguments:
 *   idx: in, unsigned idx
 * Returns: nothing. */
static void ir_visit_xy(unsigned idx);

/* Fold callback that follows one shape index stored in a packed list.
 * Arguments:
 *   acc: inout, unused accumulator
 *   shape: in, shape named by the packed index
 * Returns: acc unchanged. The visited index is recovered from the shape table. */
static void *ir_fold_visit_packed(void *acc, Shape *shape)
{
    unsigned idx;
    Shape **table = shape_table_storage();

    if (shape == 0 || table == 0) {
        return acc;
    }
    for (idx = 1u; idx < IR_SLOT_MAX; idx++) {
        if (table[idx] == shape) {
            ir_visit_xy(idx);
            break;
        }
    }
    return acc;
}

/* Visit one shape index and the child indexes stored in that shape.
 * Arguments:
 *   idx: in, shape table index to visit
 * Returns: nothing. Each reached XYShape index is recorded once. */
static void ir_visit_xy(unsigned idx)
{
    Shape *shape;
    const Shape_struct *hdr;
    unsigned k;

    if (idx == 0u || idx >= IR_SLOT_MAX || g_xy_seen[idx]) {
        return;
    }
    g_xy_seen[idx] = 1u;
    shape = shape_table_get(idx);
    if (shape == 0) {
        return;
    }
    hdr = &shape->header;
    if (hdr->tag == 7u && g_xy_fun != 0) {
        g_xy_acc = g_xy_fun(g_xy_acc, shape);
    }
    if (hdr->tag == 2u || hdr->tag == 5u) {
        const L2RShape_struct *p = &shape->l2r;
        if (p->pack != 0) {
            (void)shapepack_foldl(p->pack, ir_fold_visit_packed, 0);
        }
    } else if (hdr->tag == 3u || hdr->tag == 6u) {
        const ViewportShape_struct *c = &shape->viewport;
        ir_visit_xy(c->child_idx);
    } else if (hdr->tag == 7u) {
        const XYShape_struct *xy = &shape->xy;
        ir_visit_xy(xy->child_idx);
    } else if (hdr->tag == 4u) {
        const SwapShape_struct *sw = &shape->swap;
        unsigned n = sw->n;
        if (n > 8u) {
            n = 8u;
        }
        for (k = 0u; k < n; k++) {
            ir_visit_xy(sw->child_idx[k]);
        }
    }
}

/* Fold left over the XYShape roots reached from the static roots.
 * No unpacked array of root indexes is built. Each reached XYShape is
 * passed to fun once, in visit order.
 * Arguments:
 *   fun: in, callback fun(acc, xy_shape) that returns the next accumulator
 *   acc: in, initial accumulator
 * Returns: the accumulator after the last reached XYShape.
 * Static roots are table indexes 1..63. Packed lists on those roots stay packed
 * and are visited with shapepack_foldl. */
void *ir_fold_xy_roots(shapepack_fold_fn fun, void *acc)
{
    unsigned root;

    memset(g_xy_seen, 0, sizeof(g_xy_seen));
    g_xy_fun = fun;
    g_xy_acc = acc;
    for (root = 1u; root < IR_GC_ROOT_LIMIT; root++) {
        if (g_root_pack_used[root]) {
            (void)shapepack_foldl(g_root_pack[root], ir_fold_visit_packed, 0);
        }
        ir_visit_xy(root);
    }
    acc = g_xy_acc;
    g_xy_fun = 0;
    g_xy_acc = 0;
    return acc;
}
