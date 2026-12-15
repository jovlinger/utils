/* C library basic dispatch -- thin wrappers over generated switches.
 *
 * Python SoT: Shape.dispatch_update / dispatch_draw and
 * Shape.emit_update_dispatch_c / emit_draw_dispatch_c (emitters_c.py).
 * Generated switches: shapes/generated/dispatch.gen.c
 *   Shape_update_dispatch(self, time_millis)
 *   Shape_draw_dispatch(self)
 *
 * 1:1: ta_shape_update <-> Shape.dispatch_update
 *      ta_shape_draw   <-> Shape.dispatch_draw
 * Dirty is a shape field, not a return value. Draw has no time_millis.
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

void ta_shape_update(void *self, uint32_t time_millis);
void ta_shape_draw(void *self);

#ifdef __cplusplus
}
#endif

#endif /* SPINME_SHAPES_TA_SHAPE_DISPATCH_H */
