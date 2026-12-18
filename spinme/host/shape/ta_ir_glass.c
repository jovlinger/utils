/* Product-glass IR hook: DRAW_CORE calls this from ta_glass_paint.
 *
 * Bound XY roots go through ta_shape_update then ta_shape_paint
 * (ContentShape bake 2a, XYShape screen 2b, clear_dirty). Unbound: still
 * invoke the generated dispatch with NULL so the link is live and not
 * ir_shapes-only. IR 2b is a glass-write stub; phase1/phase2 still own
 * panel pixels (cutover WI).
 */

#include "ta_ir_glass.h"

#include "ta_shape_dispatch.h"

#define TA_IR_XY_MAX 16u

static void *g_ir_xy[TA_IR_XY_MAX];
static unsigned g_ir_xy_n;

int ta_ir_glass_add_xy(void *xy_root)
{
    if (xy_root == 0 || g_ir_xy_n >= TA_IR_XY_MAX) {
        return -1;
    }
    g_ir_xy[g_ir_xy_n++] = xy_root;
    return 0;
}

void ta_ir_glass_reset(void)
{
    g_ir_xy_n = 0u;
}

int ta_ir_glass_paint(void)
{
    unsigned i;

    if (g_ir_xy_n == 0u) {
        ta_shape_update((void *)0, 0u);
        (void)ta_shape_dirty((void *)0);
        ContentShape_paint_local_dispatch((void *)0);
        XYShape_paint_screen_dispatch((void *)0);
        Shape_clear_dirty_dispatch((void *)0);
        return 0;
    }
    for (i = 0; i < g_ir_xy_n; i++) {
        ta_shape_update(g_ir_xy[i], 0u);
        ta_shape_paint(g_ir_xy[i]);
    }
    return 1;
}
