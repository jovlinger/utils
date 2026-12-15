/* Host landing binary for generated IR update_c/draw_c units.
 *
 * Not a frozen host/tests file. host/shape remains C authority; this
 * binary only proves generated sources compile and link under host flags.
 * NULL self is a no-op in the dispatch wrappers.
 */
#include "ta_shape_dispatch.h"

int main(void)
{
    ta_shape_update((void *)0, 0u);
    ta_shape_draw((void *)0);
    return 0;
}
