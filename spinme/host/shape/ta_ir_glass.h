/* IR paint entry for product glass (host DRAW_CORE).
 *
 * Python SoT: shapes.xy.paint / paint_one. C: ta_shape_paint on XY
 * roots (2a ContentShape_paint_local_dispatch, 2b
 * XYShape_paint_screen_dispatch, then clear_dirty).
 *
 * Product pixels still come from ta_draw_phase1/phase2 until cutover.
 * This file makes ta_glass_paint call into linked IR every paint so
 * ir_shapes is no longer the sole land. Firmware ta_host static-links
 * the same units (USB nucleus).
 */
#ifndef TA_IR_GLASS_H
#define TA_IR_GLASS_H

#include "ta_shape_dispatch.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Record one XYShape root for a later ta_ir_glass_paint.
 * Arguments:
 *   xy_root: in, XYShape to paint
 * Returns: 0 on success, -1 if xy_root is NULL or the list of roots is full. */
int ta_ir_glass_add_xy(Shape *xy_root);
/* ta_ir_glass_reset -- Ta ir glass reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_ir_glass_reset(void);

/* 2a+2b+clear on bound XY roots. No roots: still enters IR dispatch
 * (NULL no-op) so the product path uses the linked twin. Returns 1 if
 * any root was painted, 0 if dispatch-only.
 * Arguments: none.
 * Returns: int. */
int ta_ir_glass_paint(void);

#ifdef __cplusplus
}
#endif

#endif /* TA_IR_GLASS_H */
