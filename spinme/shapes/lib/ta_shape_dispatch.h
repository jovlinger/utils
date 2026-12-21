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

/* Shape struct definitions.
 * This is the one definition of each struct. Generated C includes
 * this header, and the Python shape classes read the same text to
 * create their fields. */
#include <stddef.h>

/* BitMapShape_struct -- 1:1 Python BitMapShape.
 * Twins ta_shape_bitmap_t (host/shape/ta_uilayout.h).
 * Table slot: 10-bit idx, TA_SHAPE_MAX=1024 TA_SD_SLOTS=1024.
 */
typedef struct BitMapShape_struct {
    /* TA_SHAPE_TAG_BITMAP = 1; Class.enum_value */
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    /* w*h pack66; table-owned */
    ta_pack66_t *pixels;
} BitMapShape_struct;

/* L2RShape_struct -- 1:1 Python L2RShape.
 * Twins ta_shape_l2r_t (host/shape/ta_shape_l2r.h).
 * Table slot: 10-bit idx, TA_SHAPE_MAX=1024 TA_SD_SLOTS=1024.
 */
typedef struct L2RShape_struct {
    /* TA_SHAPE_TAG_L2R = 2; Class.enum_value */
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    /* optional bake; may be NULL */
    ta_pack66_t *pixels;
    /* ContentShape idxs; XY rejected */
    const uint32_t *pack;
    /* signed int8 per unpacked item */
    const int8_t *kernings;
    /* unpacked count (excl terminator) */
    size_t n_items;
} L2RShape_struct;

/* ViewportShape_struct -- 1:1 Python ViewportShape.
 * Prefix twins ta_shape_viewport_t (host/shape/ta_viewport.h).
 * IR extras motion/millisperpix map product title scroll on
 * ta_ws_update_ctx (scroll_ms, scroll_step_px, now_ms).
 * Table slot: 10-bit idx, TA_SHAPE_MAX=1024 TA_SD_SLOTS=1024.
 */
typedef struct ViewportShape_struct {
    /* TA_SHAPE_TAG_VIEWPORT = 3; Class.enum_value */
    uint8_t tag;
    uint8_t dirty;
    /* window width */
    uint16_t w;
    uint16_t h;
    /* window bake target; table-owned */
    ta_pack66_t *pixels;
    /* 10-bit ContentShape idx; TA_SD_REF_BITS */
    unsigned child_idx;
    int16_t ox;
    int16_t oy;
    /* IR; LEFT2RIGHT = product title ox */
    uint8_t motion;
    /* IR; product analog scroll_ms/scroll_step_px */
    uint32_t millisperpix;
} ViewportShape_struct;

/* SwapShape_struct -- 1:1 Python SwapShape.
 * Twins ta_shape_swap_t (host/shape/ta_shape_swap.h).
 * Table slot: 10-bit idx, TA_SHAPE_MAX=1024 TA_SD_SLOTS=1024.
 */
typedef struct SwapShape_struct {
    /* TA_SHAPE_TAG_SWAP = 4; Class.enum_value */
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    /* aliased to active child after bind */
    ta_pack66_t *pixels;
    unsigned n;
    unsigned active;
    /* ContentShape; XY rejected */
    unsigned child_idx[8];
} SwapShape_struct;

/* T2BShape_struct -- 1:1 Python T2BShape.
 * Twins ta_shape_t2b_t (host/shape/ta_shape_t2b.h).
 * Table slot: 10-bit idx, TA_SHAPE_MAX=1024 TA_SD_SLOTS=1024.
 */
typedef struct T2BShape_struct {
    /* TA_SHAPE_TAG_T2B = 5; Class.enum_value */
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    /* bake target; may be NULL */
    ta_pack66_t *pixels;
    /* ContentShape idxs; XY rejected */
    const uint32_t *pack;
    /* signed vertical gap after item */
    const int8_t *kernings;
    size_t n_items;
    /* TA_T2B_JUSTIFY_* */
    uint8_t justify;
    /* 0 = off; circle-edge LEFT/RIGHT */
    uint16_t radius;
    int16_t circle_cx;
    int16_t circle_cy;
} T2BShape_struct;

/* RecolorShape_struct -- 1:1 Python RecolorShape.
 * Twins ta_shape_recolor_t (host/shape/ta_shape_recolor.h).
 * Table slot: 10-bit idx, TA_SHAPE_MAX=1024 TA_SD_SLOTS=1024.
 */
typedef struct RecolorShape_struct {
    /* TA_SHAPE_TAG_RECOLOR = 6; Class.enum_value */
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    /* bake target; table-owned */
    ta_pack66_t *pixels;
    /* 10-bit ContentShape idx; XY rejected */
    unsigned child_idx;
    uint8_t from_r6;
    uint8_t from_g6;
    uint8_t from_b6;
    uint8_t to_r6;
    uint8_t to_g6;
    uint8_t to_b6;
} RecolorShape_struct;

/* XYShape_struct -- 1:1 Python XYShape.
 * Absolute panel place. Only XYShapes reach paint 2b screen.
 * IR tag TA_SHAPE_TAG_XY=7; not TA_SD_TAG_XY=3 (sd table).
 * Cannot nest in L2R/Viewport/T2B/Recolor/Swap.
 * Foreshadow: share_child_pixmap aliases the ContentShape child
 * pixmap (optional stub; not required to paint).
 * Table slot: 10-bit idx, TA_SHAPE_MAX=1024 TA_SD_SLOTS=1024.
 */
typedef struct XYShape_struct {
    /* TA_SHAPE_TAG_XY = 7; Class.enum_value */
    uint8_t tag;
    uint8_t dirty;
    /* panel origin */
    int16_t x;
    int16_t y;
    uint16_t w;
    uint16_t h;
    /* optional; share stub may alias child */
    ta_pack66_t *pixels;
    /* 10-bit ContentShape idx */
    unsigned child_idx;
    /* stub: 1 aliases child pixels */
    uint8_t share_child_pixmap;
} XYShape_struct;

/* Shape_struct -- 1:1 Python Shape (common table-slot header).
 * Twins the first two fields of every ta_shape_*_t.
 * Table: TA_SHAPE_MAX=1024 TA_SD_SLOTS=1024 (10-bit idx).
 * ContentShape and XYShape classes are listed separately for
 * generated switches; only XY reaches
 * paint 2b. See ir_content_reject_xy_tag.
 */
typedef struct Shape_struct {
    /* Class.enum_value / TA_SHAPE_TAG_* */
    uint8_t tag;
    uint8_t dirty;
} Shape_struct;

/* TitleCompose_struct -- 1:1 Python TitleCompose.
 * App UI (layer 3). Product analog: TITLE nest in ta_draw_glass.
 * Slot idxs are 10-bit (TA_SHAPE_MAX=1024).
 */
typedef struct TitleCompose_struct {
    /* TA_GLASS_TITLE_RC_OFF/OUTSIDE/INSIDE */
    uint8_t nest;
    /* TA_GLASS_IDX_TITLE_L2R = 905 */
    unsigned l2r_idx;
    /* TA_GLASS_IDX_TITLE_VP = 904 */
    unsigned vp_idx;
    /* TA_GLASS_IDX_TITLE_RC = 914 */
    unsigned rc_idx;
    /* Shape_struct *[TA_SHAPE_MAX] */
    void **table;
} TitleCompose_struct;

typedef struct TitleCompose_child_prefix {
    uint8_t tag;
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels;
    unsigned child_idx;
} TitleCompose_child_prefix;

/* FollowChrome_struct -- 1:1 Python FollowChrome.
 * App UI (layer 3). Product analog: ta_follow_chrome + TITLE nest.
 * Each slot is an XYShape (paint 2b) over a ContentShape child.
 * Slot idxs are 10-bit (TA_SHAPE_MAX=1024).
 */
typedef struct FollowChrome_struct {
    /* TA_GLASS_TITLE_RC_OFF/OUTSIDE/INSIDE */
    uint8_t nest;
    /* TA_FOLLOW_N = 10 */
    uint8_t n;
    /* TA_GLASS_IDX_TITLE_L2R = 905 */
    unsigned l2r_idx;
    /* TA_GLASS_IDX_TITLE_VP = 904 */
    unsigned vp_idx;
    /* TA_GLASS_IDX_TITLE_RC = 914 */
    unsigned rc_idx;
    /* TA_GLASS_IDX_FOLLOW_XY0 + slot; paint 2b roots */
    unsigned xy_idx[10];
    /* TA_GLASS_IDX_* ContentShape children */
    unsigned content_idx[10];
    /* panel origin per slot; z-order = index */
    int16_t x[10];
    int16_t y[10];
    uint16_t w[10];
    uint16_t h[10];
    /* 1 = hit target (TRANSPORT/VOLUME/NAV/DEBUG) */
    uint8_t accept_hit[10];
    /* 1 = TITLE or CLOCK */
    uint8_t high_z[10];
    /* Shape_struct *[TA_SHAPE_MAX] */
    void **table;
} FollowChrome_struct;

typedef struct FollowChrome_title_prefix {
    /* TA_GLASS_TITLE_RC_* */
    uint8_t nest;
    unsigned l2r_idx;
    unsigned vp_idx;
    unsigned rc_idx;
    void **table;
} FollowChrome_title_prefix;

typedef struct FollowChrome_xy_prefix {
    uint8_t tag;
    uint8_t dirty;
    /* panel origin */
    int16_t x;
    int16_t y;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels;
    /* 10-bit ContentShape idx */
    unsigned child_idx;
} FollowChrome_xy_prefix;


#endif /* SPINME_SHAPES_TA_SHAPE_DISPATCH_H */
