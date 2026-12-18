/* C library basic dispatch entry points.
 *
 * Thin wrappers: invoke generated Shape_*_dispatch switches (union of
 * ContentShape bake tags and XYShape paint 2b). Leaves register on the
 * split registries so generated content dispatch cannot include XY.
 *
 * ir_shape_at looks up the 10-bit table bound by ir_shape_table_bind
 * (NULL table => every lookup is NULL; dirty recurse treats that as 0).
 */

#include "ta_shape_dispatch.h"

#define IR_SLOT_MAX 1024u

static void **g_ir_slots;

void ir_shape_table_bind(void **slots)
{
    g_ir_slots = slots;
}

void *ir_shape_at(unsigned idx)
{
    if (g_ir_slots == 0 || idx >= IR_SLOT_MAX) {
        return 0;
    }
    return g_ir_slots[idx];
}

void ta_shape_update(void *self, uint32_t time_millis)
{
    Shape_update_dispatch(self, time_millis);
}

void ta_shape_draw(void *self)
{
    Shape_draw_dispatch(self);
}

int ta_shape_dirty(void *self)
{
    return Shape_dirty_dispatch(self);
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
