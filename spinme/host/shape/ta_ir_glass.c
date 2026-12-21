/* Product-glass IR hook: DRAW_CORE calls this from ta_glass_paint.
 *
 * Bound XY roots go through update_all then ta_shape_paint
 * (ContentShape bake 2a, XYShape screen 2b, clear_dirty). Unbound: still
 * invoke the generated dispatch with NULL so the link is live and not
 * ir_shapes-only. IR 2b is a glass-write stub; phase1/phase2 still own
 * panel pixels (cutover WI).
 *
 * The XYShape roots recorded by ta_ir_glass_add_xy are stored as a
 * shapepack of shape-table indexes. Paint visits that packed list with
 * shapepack_foldl and does not copy it into an array of pointers.
 */

#include "ta_ir_glass.h"

#include "ta_shape_dispatch.h"

#define TA_IR_XY_MAX 16u
#define TA_IR_XY_WORDS 8u

static uint32_t g_ir_xy_pack[TA_IR_XY_WORDS];
static unsigned g_ir_xy_n;

/* Find the shape-table index that stores shape.
 * Arguments:
 *   shape: in, shape pointer to find
 * Returns: table index 1..1023, or 0 if the shape is not in the table. */
static unsigned ta_ir_glass_index_of(const Shape *shape)
{
    unsigned idx;

    if (shape == 0) {
        return 0u;
    }
    for (idx = 1u; idx < IR_SHAPE_TABLE_SLOTS; idx++) {
        if (shape_table_get(idx) == shape) {
            return idx;
        }
    }
    return 0u;
}

/* Record one XYShape root for a later ta_ir_glass_paint.
 * The root's table index is appended to the packed list g_ir_xy_pack.
 * Arguments:
 *   xy_root: in, XYShape to paint; it must be stored in the shape table
 * Returns: 0 on success, -1 if xy_root is NULL, is not in the shape table,
 * or the packed list already has TA_IR_XY_MAX roots. */
int ta_ir_glass_add_xy(Shape *xy_root)
{
    unsigned idx;
    unsigned word_i;
    unsigned slot;

    if (xy_root == 0 || g_ir_xy_n >= TA_IR_XY_MAX) {
        return -1;
    }
    idx = ta_ir_glass_index_of(xy_root);
    if (idx == 0u) {
        return -1;
    }
    word_i = g_ir_xy_n / 3u;
    slot = g_ir_xy_n % 3u;
    if (word_i + 1u >= TA_IR_XY_WORDS) {
        return -1;
    }
    /* Three 10-bit indexes per word, tag 3 in the top bits. */
    g_ir_xy_pack[word_i] &= ~(0x3ffu << (slot * 10u));
    g_ir_xy_pack[word_i] |= 3u << 30;
    g_ir_xy_pack[word_i] |= (idx & 0x3ffu) << (slot * 10u);
    g_ir_xy_n++;
    /* Terminator word after the last data word: its last index is 0. */
    if ((g_ir_xy_n % 3u) == 0u) {
        g_ir_xy_pack[g_ir_xy_n / 3u] = 3u << 30;
    }
    return 0;
}

/* Forget every XYShape root recorded for ta_ir_glass_paint.
 * Arguments: none.
 * Returns: nothing. */
void ta_ir_glass_reset(void)
{
    unsigned i;

    g_ir_xy_n = 0u;
    for (i = 0u; i < TA_IR_XY_WORDS; i++) {
        g_ir_xy_pack[i] = 0u;
    }
}

/* Paint one XYShape root from the packed root list.
 * Arguments:
 *   acc: inout, accumulator, unchanged
 *   shape: inout, XYShape root named by the packed index
 * Returns: acc unchanged. */
static void *ta_ir_glass_fold_paint(void *acc, Shape *shape)
{
    if (shape != 0) {
        ta_shape_paint(shape);
    }
    return acc;
}

/* Paint the XYShape roots recorded by ta_ir_glass_add_xy.
 * With no recorded roots, call the generated dispatch with NULL so the
 * linked IR code is still entered. The recorded roots stay packed and
 * are visited by shapepack_foldl.
 * Arguments: none.
 * Returns: 1 if any root was painted, 0 if only the NULL dispatch ran. */
int ta_ir_glass_paint(void)
{
    if (g_ir_xy_n == 0u) {
        update_all(0u);
        (void)is_dirty((Shape *)0);
        ContentShape_paint_local_dispatch((Shape *)0);
        XYShape_paint_screen_dispatch((Shape *)0);
        Shape_clear_dirty_dispatch((Shape *)0);
        return 0;
    }
    update_all(0u);
    (void)shapepack_foldl(g_ir_xy_pack, ta_ir_glass_fold_paint, 0);
    return 1;
}
