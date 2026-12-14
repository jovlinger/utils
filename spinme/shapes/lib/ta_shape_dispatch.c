/* C library basic dispatch entry points.
 *
 * Thin wrappers: invoke generated Shape_*_dispatch switches. Viewport is
 * wired through Shape.register(ViewportShape) into those switches.
 */

#include "ta_shape_dispatch.h"

void ta_shape_update(void *self, uint32_t time_millis)
{
    Shape_update_dispatch(self, time_millis);
}

void ta_shape_draw(void *self)
{
    Shape_draw_dispatch(self);
}
