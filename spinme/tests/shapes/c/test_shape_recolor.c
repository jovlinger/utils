/*
 * Demo + test: RecolorShape (TA_SHAPE_TAG_RECOLOR).
 *
 * Wraps a child; remaps exact from RGB -> to RGB; a2 unchanged.
 * White (0x3f,0x3f,0x3f) a2=1 becomes red with a2=1; holes stay holes.
 * Nesting with Viewport: test_compose_timed.c.
 */
#include "ta_shape_recolor.h"
#include "ta_uilayout.h"

#include <stdio.h>
#include <string.h>

static int failures;
static int checks;

#define CHECK(cond)                                                            \
    do {                                                                       \
        checks++;                                                              \
        if (!(cond)) {                                                         \
            failures++;                                                        \
            fprintf(stderr, "%s:%d: CHECK failed: %s\n", __FILE__, __LINE__,   \
                    #cond);                                                    \
        }                                                                      \
    } while (0)

/* main -- Run this test program and return 0 when every check passes.
 * Arguments: none.
 * Returns: 0 if the test passed, otherwise nonzero. */
int main(void) {
    ta_pack66_t child_px[4];
    ta_pack66_t out_px[4];
    ta_shape_bitmap_t child;
    ta_shape_recolor_t rc;
    uint8_t r;
    uint8_t g;
    uint8_t b;
    uint8_t a;

    child_px[0] = ta_pack66_rgba(0x3f, 0x3f, 0x3f, 1); /* white soft */
    child_px[1] = ta_pack66_rgba(0x3f, 0x3f, 0x3f, 3); /* white solid */
    child_px[2] = TA_PACK66_TRANSPARENT;
    child_px[3] = ta_pack66_rgba(0x10, 0x20, 0x30, 3); /* other RGB */

    memset(&child, 0, sizeof(child));
    child.tag = TA_SHAPE_TAG_BITMAP;
    child.w = 2;
    child.h = 2;
    child.pixels = child_px;

    memset(&rc, 0, sizeof(rc));
    rc.tag = TA_SHAPE_TAG_RECOLOR;
    rc.pixels = out_px;
    rc.child_idx = 1;
    rc.from_r6 = 0x3f;
    rc.from_g6 = 0x3f;
    rc.from_b6 = 0x3f;
    rc.to_r6 = 0x3f;
    rc.to_g6 = 0;
    rc.to_b6 = 0; /* white -> red */

    ta_shape_table_reset();
    CHECK(ta_shape_table_set(1, &child) == 0);
    CHECK(ta_shape_recolor_bake(&rc) == 0);
    CHECK(rc.w == 2 && rc.h == 2);

    ta_unpack66(out_px[0], &r, &g, &b, &a);
    CHECK(r == 0x3f && g == 0 && b == 0 && a == 1);
    ta_unpack66(out_px[1], &r, &g, &b, &a);
    CHECK(r == 0x3f && g == 0 && b == 0 && a == 3);
    CHECK(out_px[2] == TA_PACK66_TRANSPARENT);
    ta_unpack66(out_px[3], &r, &g, &b, &a);
    CHECK(r == 0x10 && g == 0x20 && b == 0x30 && a == 3);

    /* Yellowish mid grey example (666 -> 345 on a 0..6 dial * ~10). */
    rc.to_r6 = 30;
    rc.to_g6 = 40;
    rc.to_b6 = 50;
    CHECK(ta_shape_recolor_bake(&rc) == 0);
    ta_unpack66(out_px[0], &r, &g, &b, &a);
    CHECK(r == 30 && g == 40 && b == 50 && a == 1);

    if (failures != 0) {
        fprintf(stderr, "test_shape_recolor: %d/%d checks failed\n", failures,
                checks);
        return 1;
    }
    printf("test_shape_recolor: %d checks ok\n", checks);
    return 0;
}
