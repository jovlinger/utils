/* Host landing binary for generated IR update_c/draw_c/dirty_c units.
 *
 * Not a frozen host/tests file. host/shape remains C authority; this
 * binary only proves generated sources compile and link under host flags.
 * NULL self is a no-op in the dispatch wrappers (dirty -> 0).
 *
 * Also probes ir_content_reject_xy_tag / ir_tag_is_content so the XY
 * reject helper. Product glass also links these units via DRAW_CORE.
 */
#include "ta_shape_dispatch.h"

#include <stdint.h>

/* TitleCompose_update -- TitleCompose update.
 * Arguments:
 *   self: inout, TitleCompose_struct *self
 *   time_millis: in, uint32_t time_millis
 * Returns: nothing. */
void TitleCompose_update(TitleCompose_struct *self, uint32_t time_millis);
/* TitleCompose_draw -- TitleCompose draw.
 * Arguments:
 *   self: inout, TitleCompose_struct *self
 * Returns: nothing. */
void TitleCompose_draw(TitleCompose_struct *self);
/* FollowChrome_update -- FollowChrome update.
 * Arguments:
 *   self: inout, FollowChrome_struct *self
 *   time_millis: in, uint32_t time_millis
 * Returns: nothing. */
void FollowChrome_update(FollowChrome_struct *self, uint32_t time_millis);
/* FollowChrome_draw -- FollowChrome draw.
 * Arguments:
 *   self: inout, FollowChrome_struct *self
 * Returns: nothing. */
void FollowChrome_draw(FollowChrome_struct *self);
/* FollowChrome_paint -- FollowChrome paint.
 * Arguments:
 *   self: inout, FollowChrome_struct *self
 * Returns: nothing. */
void FollowChrome_paint(FollowChrome_struct *self);

/* main -- Main.
 * Arguments: none.
 * Returns: int. */
int main(void)
{
    update_all(0u);
    draw_all();
    if (is_dirty((Shape *)0) != 0) {
        return 1;
    }
    if (ContentShape_dirty_dispatch((Shape *)0) != 0) {
        return 1;
    }
    if (XYShape_dirty_dispatch((Shape *)0) != 0) {
        return 1;
    }
    ContentShape_paint_local_dispatch((Shape *)0);
    ContentShape_paint_screen_dispatch((Shape *)0);
    ContentShape_clear_dirty_dispatch((Shape *)0);
    XYShape_paint_local_dispatch((Shape *)0);
    XYShape_paint_screen_dispatch((Shape *)0);
    XYShape_clear_dirty_dispatch((Shape *)0);
    ta_shape_paint_local((Shape *)0);
    ta_shape_paint_screen((Shape *)0);
    ta_shape_clear_dirty((Shape *)0);
    ta_shape_paint((Shape *)0);
    ir_paint_pack_local((const uint32_t *)0);
    ir_clear_pack_dirty((const uint32_t *)0);
    if (shape_table_get(0u) != (Shape *)0) {
        return 1;
    }
    if (ir_check_pack_dirty((const uint32_t *)0) != 0) {
        return 1;
    }
    TitleCompose_update((TitleCompose_struct *)0, 0u);
    TitleCompose_draw((TitleCompose_struct *)0);
    FollowChrome_update((FollowChrome_struct *)0, 0u);
    FollowChrome_draw((FollowChrome_struct *)0);
    FollowChrome_paint((FollowChrome_struct *)0);
    if (!ir_content_reject_xy_tag((uint8_t)7)) {
        return 1;
    }
    if (ir_content_reject_xy_tag((uint8_t)2)) {
        return 1;
    }
    if (!ir_tag_is_content((uint8_t)2)) {
        return 1;
    }
    if (ir_tag_is_content((uint8_t)7)) {
        return 1;
    }
    return 0;
}
