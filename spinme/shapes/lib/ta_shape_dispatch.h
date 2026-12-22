/* C library for the shape table, packed shape lists, and paint.
 *
 * Python module-level functions: update_all / draw_all / is_dirty.
 * Generated switches: shapes/generated/dispatch.gen.c
 *   update_all(time_millis)                      -- update each shape in the table
 *   draw_all()                                   -- draw each shape in the table
 *   is_dirty(shape)                              -- dirty query for one shape
 *   ContentShape_dirty_dispatch                  -- dirty query limited to content shapes
 *   ContentShape_paint_local_dispatch            -- paint 2a stay dirty
 *   XYShape_dirty_dispatch                       -- dirty query limited to XYShape
 *   XYShape_paint_screen_dispatch                -- paint 2b glass
 *   Shape_clear_dirty_dispatch                   -- after 2b
 *
 *      ta_shape_paint_local  <-> Shape.dispatch_paint_local
 *      ta_shape_paint_screen <-> XYShape.dispatch_paint_screen
 *      ta_shape_clear_dirty  <-> Shape.dispatch_clear_dirty
 *      ta_shape_paint        <-> Python paint_one (2a+2b+clear)
 * Dirty field is uint8, not a return from update. Draw has no time_millis.
 * is_dirty returns 1 if the shape or a child it contains is dirty, else 0.
 * is_dirty does not change the dirty field. clear_dirty sets dirty to 0.
 *
 * XY-in-L2R reject: ir_content_reject_xy_tag / ir_content_assert_child_tag.
 * Content dirty queries select subclasses of ContentShape from the one
 * global list shape_classes, so XYShape is excluded.
 * Shape table: shape_table_set / shape_table_get (10-bit idx).
 * Python twins: shape_table_set / shape_table_get, module-level in shape.py.
 *
 * Host DRAW_CORE and firmware ta_host static-link generated units plus
 * this wrapper (ta_ir_glass_paint from ta_glass_paint). ir_shapes remains
 * smoke. Do not edit host/tests (cutover WI).
 */
#ifndef SPINME_SHAPES_TA_SHAPE_DISPATCH_H
#define SPINME_SHAPES_TA_SHAPE_DISPATCH_H

#include <stdint.h>

/* Union of every shape struct. A pointer to any shape is Shape *.
 * The union definition is below the struct definitions. */
typedef union Shape Shape;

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
/* update_all -- Update all.
 * Arguments:
 *   time_millis: in, uint32_t time_millis
 * Returns: nothing. */
void update_all(uint32_t time_millis);
/* draw_all -- Draw all.
 * Arguments: none.
 * Returns: nothing. */
void draw_all(void);
/* is_dirty -- Is dirty.
 * Arguments:
 *   shape: inout, Shape *shape
 * Returns: int. */
int is_dirty(Shape *shape);
/* Shape_paint_local_dispatch -- Shape paint local dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void Shape_paint_local_dispatch(Shape *self);
/* Shape_paint_screen_dispatch -- Shape paint screen dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void Shape_paint_screen_dispatch(Shape *self);
/* Shape_clear_dirty_dispatch -- Shape clear dirty dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void Shape_clear_dirty_dispatch(Shape *self);
/* ContentShape_dirty_dispatch -- ContentShape dirty dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: int. */
int ContentShape_dirty_dispatch(Shape *self);
/* ContentShape_paint_local_dispatch -- ContentShape paint local dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void ContentShape_paint_local_dispatch(Shape *self);
/* ContentShape_paint_screen_dispatch -- ContentShape paint screen dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void ContentShape_paint_screen_dispatch(Shape *self);
/* ContentShape_clear_dirty_dispatch -- ContentShape clear dirty dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void ContentShape_clear_dirty_dispatch(Shape *self);
/* XYShape_dirty_dispatch -- XYShape dirty dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: int. */
int XYShape_dirty_dispatch(Shape *self);
/* XYShape_paint_local_dispatch -- XYShape paint local dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void XYShape_paint_local_dispatch(Shape *self);
/* XYShape_paint_screen_dispatch -- XYShape paint screen dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void XYShape_paint_screen_dispatch(Shape *self);
/* XYShape_clear_dirty_dispatch -- XYShape clear dirty dispatch.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void XYShape_clear_dirty_dispatch(Shape *self);

/* ir_content_reject_xy_tag -- Ir content reject xy tag.
 * Arguments:
 *   child_tag: in, uint8_t child_tag
 * Returns: int. */
int ir_content_reject_xy_tag(uint8_t child_tag);
/* ir_tag_is_content -- Ir tag is content.
 * Arguments:
 *   tag: in, uint8_t tag
 * Returns: int. */
int ir_tag_is_content(uint8_t tag);
/* ir_content_assert_child_tag -- Ir content assert child tag.
 * Arguments:
 *   child_tag: in, uint8_t child_tag
 * Returns: nothing. */
void ir_content_assert_child_tag(uint8_t child_tag);

/* ir_check_pack_dirty -- Ir check pack dirty.
 * Arguments:
 *   pack: in, const uint32_t *pack
 * Returns: int. */
int ir_check_pack_dirty(const uint32_t *pack);
/* ir_paint_pack_local -- Ir paint pack local.
 * Arguments:
 *   pack: in, const uint32_t *pack
 * Returns: nothing. */
void ir_paint_pack_local(const uint32_t *pack);
/* ir_clear_pack_dirty -- Ir clear pack dirty.
 * Arguments:
 *   pack: in, const uint32_t *pack
 * Returns: nothing. */
void ir_clear_pack_dirty(const uint32_t *pack);

/* Store one shape at index idx of the static shape table.
 * Python twin: shape_table_set(idx, shape).
 * Arguments:
 *   idx: in, unsigned idx
 *   shape: inout, Shape *shape
 * Returns: nothing. */
void shape_table_set(unsigned idx, Shape *shape);
/* Return the shape at index idx, or NULL.
 * Python twin: shape_table_get(idx).
 * Arguments:
 *   idx: in, unsigned idx
 * Returns: Shape *. */
Shape *shape_table_get(unsigned idx);
/* Empty every entry of the static shape table.
 * Python twin: shape_table_clear().
 * Arguments: none.
 * Returns: nothing. */
void shape_table_clear(void);

/* Fold callback: acc and one shape pointer produce the next acc. */
typedef void *(*shapepack_fold_fn)(void *acc, Shape *shape);

/* Fold left over the shapes stored in the shape table.
 * fun is called once for each occupied slot, from index 0 through 1023.
 * Empty slots are skipped. Returns the final accumulator.
 * Python twin: shape_table_foldl.
 * Arguments:
 *   fun: in, callback fun(acc, shape) returning the next accumulator
 *   acc: inout, void *acc
 * Returns: void *. */
void *shape_table_foldl(shapepack_fold_fn fun, void *acc);

/* Fold left over a packed shape list, without unpacking it into an array.
 * fun is called once for each nonzero shape index, in list order.
 * Returns the final accumulator.
 * Arguments:
 *   pack: in, const uint32_t *pack
 *   fun: in, shapepack_fold_fn fun
 *   acc: inout, void *acc
 * Returns: void *. */
void *shapepack_foldl(const uint32_t *pack, shapepack_fold_fn fun, void *acc);

/* Return the shape index at position i of a packed shape list.
 * Position i counts nonzero indexes from 0. Returns 0 if i is past the end.
 * The lookup walks the packed words, so it is O(n).
 * Arguments:
 *   pack: in, const uint32_t *pack
 *   i: in, unsigned i
 * Returns: unsigned. */
unsigned shapepack_get(const uint32_t *pack, unsigned i);

/* Replace the shape index at position i of a packed shape list.
 * If the new index fits the width of its word, the bits are changed in place.
 * Otherwise the whole packed list is rewritten with 10-bit indexes.
 * One actor owns the list while it is rewritten.
 * cap is the number of words available in pack.
 * Returns 0 on success and -1 on failure.
 * Arguments:
 *   pack: inout, uint32_t *pack
 *   cap: in, unsigned cap
 *   i: in, unsigned i
 *   idx: in, unsigned idx
 * Returns: int. */
int shapepack_set(uint32_t *pack, unsigned cap, unsigned i, unsigned idx);

/* Static GC roots are table indexes with idx < 64.
 * Python twin: shapes/mem.py. */
#define IR_GC_ROOT_LIMIT 64u
#define IR_XY_ROOT_LIST_IDX 63u

/* Store shape indexes as a shapepack on static root root_idx.
 * Python twin: static_root_list_set. 0 or -1.
 * Arguments:
 *   root_idx: in, unsigned root_idx
 *   idxs: in, const unsigned *idxs
 *   n: in, unsigned n
 * Returns: int. */
int ir_set_static_root_list(unsigned root_idx, const unsigned *idxs, unsigned n);

/* ir_clear_static_root_lists -- Ir clear static root lists.
 * Arguments: none.
 * Returns: nothing. */
void ir_clear_static_root_lists(void);

/* Fold left over the XYShape roots reached by recursive trace from
 * static roots with idx < 64. No unpacked array of roots is built.
 * Arguments:
 *   fun: in, callback fun(acc, xy_shape) returning the next accumulator
 *   acc: in, initial accumulator
 * Returns: accumulator after the last reached XYShape.
 * Python twin: fold_xy_roots. */
void *ir_fold_xy_roots(shapepack_fold_fn fun, void *acc);

/* ta_shape_paint_local -- Ta shape paint local.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void ta_shape_paint_local(Shape *self);
/* ta_shape_paint_screen -- Ta shape paint screen.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void ta_shape_paint_screen(Shape *self);
/* ta_shape_clear_dirty -- Ta shape clear dirty.
 * Arguments:
 *   self: inout, Shape *self
 * Returns: nothing. */
void ta_shape_clear_dirty(Shape *self);
/* ta_shape_paint -- Ta shape paint.
 * Arguments:
 *   xy_root: inout, Shape *xy_root
 * Returns: nothing. */
void ta_shape_paint(Shape *xy_root);

#ifdef __cplusplus
}
#endif

/* Shape struct definitions.
 * This is the one definition of each struct. Generated C includes
 * this header, and cffi reads the same text to create the Python fields. */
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
 * The one global list of shape classes supplies the generated switch cases.
 * Only XYShape reaches paint 2b. See ir_content_reject_xy_tag.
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
    /* Shape *[TA_SHAPE_MAX] */
    Shape **table;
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
    /* Shape *[TA_SHAPE_MAX] */
    Shape **table;
} FollowChrome_struct;

typedef struct FollowChrome_title_prefix {
    /* TA_GLASS_TITLE_RC_* */
    uint8_t nest;
    unsigned l2r_idx;
    unsigned vp_idx;
    unsigned rc_idx;
    Shape **table;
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


/* Shape -- union type for a pointer to any shape struct.
 * Every member starts with tag and dirty, so header.tag reads the tag
 * of whichever shape struct is stored at that address.
 */
union Shape {
    Shape_struct header;
    BitMapShape_struct bitmap;
    L2RShape_struct l2r;
    ViewportShape_struct viewport;
    SwapShape_struct swap;
    T2BShape_struct t2b;
    RecolorShape_struct recolor;
    XYShape_struct xy;
};

#endif /* SPINME_SHAPES_TA_SHAPE_DISPATCH_H */
