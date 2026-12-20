/* C library basic dispatch -- thin wrappers over generated switches.
 *
 * Python module-level functions: update_all / draw_all / is_dirty /
 * older class methods Shape.dispatch_update / dispatch_draw / dispatch_dirty /
 * dispatch_paint_local / dispatch_paint_screen / dispatch_clear_dirty and
 * Shape.emit_*_dispatch_c (emitters_c.py).
 * Generated switches: shapes/generated/dispatch.gen.c
 *   update_all(time_millis)                      -- update each shape in the table
 *   draw_all()                                   -- draw each shape in the table
 *   is_dirty(shape)                              -- dirty query for one shape
 *   Shape_update_dispatch / Shape_draw_dispatch / Shape_dirty_dispatch
 *                                                -- older names of those three
 *   ContentShape_update_dispatch / ContentShape_draw_dispatch  -- bake 2a
 *   ContentShape_dirty_dispatch                  -- content recurse
 *   ContentShape_paint_local_dispatch            -- paint 2a stay dirty
 *   XYShape_update_dispatch / XYShape_draw_dispatch            -- paint 2b
 *   XYShape_dirty_dispatch
 *   XYShape_paint_screen_dispatch                -- paint 2b glass
 *   Shape_clear_dirty_dispatch                   -- after 2b
 *
 * 1:1: ta_shape_update <-> update_all
 *      ta_shape_draw   <-> draw_all
 *      ta_shape_dirty  <-> is_dirty
 *      ta_shape_paint_local  <-> Shape.dispatch_paint_local
 *      ta_shape_paint_screen <-> XYShape.dispatch_paint_screen
 *      ta_shape_clear_dirty  <-> Shape.dispatch_clear_dirty
 *      ta_shape_paint        <-> Python paint_one (2a+2b+clear)
 * Dirty field is uint8, not a return from update. Draw has no time_millis.
 * any_dirty / *_dirty is the Target 1.5 query (int 0/1).
 *
 * XY-in-L2R reject: ir_content_reject_xy_tag / ir_content_assert_child_tag.
 * dirty_c walks ContentShape.walk_for_dirty vs XYShape.walk_for_dirty.
 * Slot table: ir_shape_table_set / ir_shape_get (10-bit idx).
 * Python twins: shape_table_set / shape_table_get, module-level in shape.py.
 *
 * Host DRAW_CORE and firmware ta_host static-link generated units plus
 * this wrapper (ta_ir_glass_paint from ta_glass_paint). ir_shapes remains
 * smoke. Do not edit host/tests (cutover WI).
 */
#ifndef SPINME_SHAPES_TA_SHAPE_DISPATCH_H
#define SPINME_SHAPES_TA_SHAPE_DISPATCH_H

#include <stdint.h>

/* pack66 word for generated IR compilation units.
 * Host compile (-DSPINME_IR_HOST) uses ta_uilayout.h.
 * Standalone compile uses a local uint32_t typedef.
 */
#ifndef SPINME_IR_PACK66_H
#define SPINME_IR_PACK66_H
#ifdef SPINME_IR_HOST
#include "ta_uilayout.h"
#else
typedef uint32_t ta_pack66_t;
#endif
#endif /* SPINME_IR_PACK66_H */

#ifdef __cplusplus
extern "C" {
#endif

/* Update or draw each shape stored in the 10-bit shape table. */
#define IR_SHAPE_TABLE_SLOTS 1024u
void update_all(uint32_t time_millis);
void draw_all(void);
int is_dirty(void *shape);
/* Older names of update_all, draw_all, and is_dirty. */
void Shape_update_dispatch(uint32_t time_millis);
void Shape_draw_dispatch(void);
int Shape_dirty_dispatch(void *self);
void Shape_paint_local_dispatch(void *self);
void Shape_paint_screen_dispatch(void *self);
void Shape_clear_dirty_dispatch(void *self);
void ContentShape_update_dispatch(uint32_t time_millis);
void ContentShape_draw_dispatch(void);
int ContentShape_dirty_dispatch(void *self);
void ContentShape_paint_local_dispatch(void *self);
void ContentShape_paint_screen_dispatch(void *self);
void ContentShape_clear_dirty_dispatch(void *self);
void XYShape_update_dispatch(uint32_t time_millis);
void XYShape_draw_dispatch(void);
int XYShape_dirty_dispatch(void *self);
void XYShape_paint_local_dispatch(void *self);
void XYShape_paint_screen_dispatch(void *self);
void XYShape_clear_dirty_dispatch(void *self);

int ir_content_reject_xy_tag(uint8_t child_tag);
int ir_tag_is_content(uint8_t tag);
void ir_content_assert_child_tag(uint8_t child_tag);

int ir_pack_any_dirty(const uint32_t *pack);
void ir_pack_paint_local(const uint32_t *pack);
void ir_pack_clear_dirty(const uint32_t *pack);
void ir_shape_table_set(void **slots);
void *ir_shape_get(unsigned idx);
/* Older names of ir_shape_table_set and ir_shape_get. */
void ir_shape_table_bind(void **slots);
void *ir_shape_at(unsigned idx);

/* Static GC roots are table indexes with idx < 64.
 * Python twin: shapes/mem.py. */
#define IR_GC_ROOT_LIMIT 64u
#define IR_XY_ROOT_LIST_IDX 63u

/* Store shape indexes as a shapepack on static root root_idx.
 * Python twin: bind_static_root_list. 0 or -1. */
int ir_bind_static_root_list(unsigned root_idx, const unsigned *idxs, unsigned n);

void ir_clear_static_root_lists(void);

/* Shapepack unpack. Ends after the word whose last index is 0.
 * Python twin: shapepack_unpack. */
unsigned ir_shapepack_unpack(const uint32_t *pack, unsigned *out, unsigned cap);

/* XYShape indexes reached by recursive trace from static roots idx < 64.
 * Python twin: collect_xy_roots. Returns the count written to out. */
unsigned ir_collect_xy_roots(unsigned *out, unsigned cap);

void ta_shape_update(uint32_t time_millis);
void ta_shape_draw(void);
int ta_shape_dirty(void *self);
void ta_shape_paint_local(void *self);
void ta_shape_paint_screen(void *self);
void ta_shape_clear_dirty(void *self);
void ta_shape_paint(void *xy_root);

#ifdef __cplusplus
}
#endif

#endif /* SPINME_SHAPES_TA_SHAPE_DISPATCH_H */
