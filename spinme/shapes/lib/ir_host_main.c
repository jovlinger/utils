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

void TitleCompose_update(void *self, uint32_t time_millis);
void TitleCompose_draw(void *self);
void FollowChrome_update(void *self, uint32_t time_millis);
void FollowChrome_draw(void *self);
void FollowChrome_paint(void *self);

int main(void)
{
    ta_shape_update((void *)0, 0u);
    ta_shape_draw((void *)0);
    if (ta_shape_dirty((void *)0) != 0) {
        return 1;
    }
    ContentShape_update_dispatch((void *)0, 0u);
    ContentShape_draw_dispatch((void *)0);
    if (ContentShape_dirty_dispatch((void *)0) != 0) {
        return 1;
    }
    XYShape_update_dispatch((void *)0, 0u);
    XYShape_draw_dispatch((void *)0);
    if (XYShape_dirty_dispatch((void *)0) != 0) {
        return 1;
    }
    ContentShape_paint_local_dispatch((void *)0);
    ContentShape_paint_screen_dispatch((void *)0);
    ContentShape_clear_dirty_dispatch((void *)0);
    XYShape_paint_local_dispatch((void *)0);
    XYShape_paint_screen_dispatch((void *)0);
    XYShape_clear_dirty_dispatch((void *)0);
    ta_shape_paint_local((void *)0);
    ta_shape_paint_screen((void *)0);
    ta_shape_clear_dirty((void *)0);
    ta_shape_paint((void *)0);
    ir_pack_paint_local((const uint32_t *)0);
    ir_pack_clear_dirty((const uint32_t *)0);
    if (ir_shape_at(0u) != (void *)0) {
        return 1;
    }
    if (ir_pack_any_dirty((const uint32_t *)0) != 0) {
        return 1;
    }
    TitleCompose_update((void *)0, 0u);
    TitleCompose_draw((void *)0);
    FollowChrome_update((void *)0, 0u);
    FollowChrome_draw((void *)0);
    FollowChrome_paint((void *)0);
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
