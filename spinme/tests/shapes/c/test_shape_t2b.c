/* ShapeT2B: top-to-bottom pack, H justify, optional circle-edge ox. */
#include "ta_shape_t2b.h"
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
    uint32_t words[8];
    size_t nw;
    unsigned idxs[] = {1, 2, 3};
    ta_pack66_t pix = ta_pack66_rgba(1, 1, 1, 3);
    ta_shape_bitmap_t a, b, c;
    ta_shape_t2b_t t2b;
    int8_t kern[] = {2, 1, 0};
    int ox;

    CHECK(ta_t2b_isqrt(0) == 0);
    CHECK(ta_t2b_isqrt(1) == 1);
    CHECK(ta_t2b_isqrt(144) == 12);
    CHECK(ta_t2b_isqrt(2) == 1);

    memset(&a, 0, sizeof(a));
    memset(&b, 0, sizeof(b));
    memset(&c, 0, sizeof(c));
    a.tag = TA_SHAPE_TAG_BITMAP;
    a.w = 10;
    a.h = 8;
    a.pixels = &pix;
    b.tag = TA_SHAPE_TAG_BITMAP;
    b.w = 5;
    b.h = 12;
    b.pixels = &pix;
    c.tag = TA_SHAPE_TAG_BITMAP;
    c.w = 3;
    c.h = 4;
    c.pixels = &pix;

    ta_shape_table_reset();
    CHECK(ta_shape_table_set(1, &a) == 0);
    CHECK(ta_shape_table_set(2, &b) == 0);
    CHECK(ta_shape_table_set(3, &c) == 0);

    CHECK(ta_shapepack_encode(words, 8, &nw, idxs, 3, TA_PACK_TAG_3x10) == 0);
    memset(&t2b, 0, sizeof(t2b));
    t2b.tag = TA_SHAPE_TAG_T2B;
    t2b.pack = words;
    t2b.kernings = kern;
    t2b.n_items = 3;
    t2b.justify = TA_T2B_JUSTIFY_LEFT;
    CHECK(ta_shape_t2b_compute_size(&t2b) == 0);
    /* w = max(10,5,3)=10; h = 8+2 + 12+1 + 4+0 = 27 */
    CHECK(t2b.w == 10);
    CHECK(t2b.h == 27);

    t2b.w = 20;
    t2b.justify = TA_T2B_JUSTIFY_LEFT;
    t2b.radius = 0;
    CHECK(ta_t2b_child_ox(&t2b, 0, 0, 10) == 0);
    t2b.justify = TA_T2B_JUSTIFY_RIGHT;
    CHECK(ta_t2b_child_ox(&t2b, 0, 0, 10) == 10);
    t2b.justify = TA_T2B_JUSTIFY_CENTER;
    CHECK(ta_t2b_child_ox(&t2b, 0, 0, 10) == 5);

    /* Circle r=100 at (100,100); at cy, left edge x=0, right edge x=200. */
    t2b.radius = 100;
    t2b.circle_cx = 100;
    t2b.circle_cy = 100;
    t2b.w = 200;
    t2b.justify = TA_T2B_JUSTIFY_LEFT;
    ox = ta_t2b_child_ox(&t2b, 0, 100, 10);
    CHECK(ox == 0); /* cx - r = 0 */
    t2b.justify = TA_T2B_JUSTIFY_RIGHT;
    ox = ta_t2b_child_ox(&t2b, 0, 100, 10);
    CHECK(ox == 190); /* cx + r - w = 200 - 10 */

    if (failures != 0) {
        fprintf(stderr, "test_shape_t2b: %d/%d checks failed\n", failures,
                checks);
        return 1;
    }
    printf("test_shape_t2b: %d checks ok\n", checks);
    return 0;
}
