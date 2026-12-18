/* C library basic dispatch -- thin wrappers over generated switches.
 *
 * Python SoT: Shape.dispatch_update / dispatch_draw and
 * Shape.emit_update_dispatch_c / emit_draw_dispatch_c (emitters_c.py).
 * Generated switches: shapes/generated/dispatch.gen.c
 *   Shape_update_dispatch(self, time_millis)     -- union
 *   Shape_draw_dispatch(self)
 *   ContentShape_update_dispatch / ContentShape_draw_dispatch  -- bake 2a
 *   XYShape_update_dispatch / XYShape_draw_dispatch            -- paint 2b
 *
 * 1:1: ta_shape_update <-> Shape.dispatch_update
 *      ta_shape_draw   <-> Shape.dispatch_draw
 * Dirty is a shape field, not a return value. Draw has no time_millis.
 *
 * XY-in-L2R reject: ir_content_reject_xy_tag / ir_content_assert_child_tag.
 * dirty_c (later) walks ContentShape.walk_for_dirty vs XYShape.walk_for_dirty.
 *
 * Host landing: spinme/host/Makefile builds build/ir_shapes from generated
 * units plus this wrapper. Not linked into DRAW_CORE. Do not edit host/tests.
 */
#ifndef SPINME_SHAPES_TA_SHAPE_DISPATCH_H
#define SPINME_SHAPES_TA_SHAPE_DISPATCH_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

void Shape_update_dispatch(void *self, uint32_t time_millis);
void Shape_draw_dispatch(void *self);
void ContentShape_update_dispatch(void *self, uint32_t time_millis);
void ContentShape_draw_dispatch(void *self);
void XYShape_update_dispatch(void *self, uint32_t time_millis);
void XYShape_draw_dispatch(void *self);

int ir_content_reject_xy_tag(uint8_t child_tag);
int ir_tag_is_content(uint8_t tag);
void ir_content_assert_child_tag(uint8_t child_tag);

void ta_shape_update(void *self, uint32_t time_millis);
void ta_shape_draw(void *self);

#ifdef __cplusplus
}
#endif

#endif /* SPINME_SHAPES_TA_SHAPE_DISPATCH_H */
