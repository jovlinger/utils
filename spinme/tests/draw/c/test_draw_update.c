/* update marks defs/dirty and shadow-propagates without rewriting pixels.
 * Represent-time lives in Waveshare app ta_ws_ui (library is walk-only). */
#include "ta_draw_update.h"
#include "ta_shape_l2r.h"
#include "ta_uilayout.h"
#include "ta_viewport.h"
#include "ta_ws_ui.h"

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
    ta_pack66_t glyph_px = ta_pack66_rgba(2, 2, 2, 3);
    ta_pack66_t clock_px[8];
    ta_pack66_t clock_px_before[8];
    ta_shape_bitmap_t digits[10];
    ta_shape_bitmap_t chrome;
    uint32_t clock_pack[8];
    ta_shape_l2r_t clock;
    ta_uilayout_t uilo[2];
    unsigned shadow[] = {20}; /* chrome higher than clock */
    ta_draw_node_t nodes[2];
    ta_draw_scene_t scene;
    int d;

    memset(clock_px, 0x5a, sizeof(clock_px));
    memcpy(clock_px_before, clock_px, sizeof(clock_px));

    ta_shape_table_reset();
    for (d = 0; d < 10; d++) {
        memset(&digits[d], 0, sizeof(digits[d]));
        digits[d].tag = TA_SHAPE_TAG_BITMAP;
        digits[d].w = 4;
        digits[d].h = 8;
        digits[d].pixels = &glyph_px;
        CHECK(ta_shape_table_set((unsigned)(d + 1), &digits[d]) == 0);
    }

    memset(&chrome, 0, sizeof(chrome));
    chrome.tag = TA_SHAPE_TAG_BITMAP;
    chrome.w = 40;
    chrome.h = 40;
    chrome.dirty = 0;
    chrome.pixels = &glyph_px;
    CHECK(ta_shape_table_set(20, &chrome) == 0);

    memset(&clock, 0, sizeof(clock));
    clock.tag = TA_SHAPE_TAG_L2R;
    clock.dirty = 0;
    clock.pack = clock_pack;
    clock.pixels = clock_px;
    CHECK(ta_shape_table_set(10, (ta_shape_bitmap_t *)(void *)&clock) == 0);

    uilo[0] = ta_uilo_make(0, 0, 0, 10);  /* clock */
    uilo[1] = ta_uilo_make(0, 0, 0, 20);  /* chrome */

    memset(nodes, 0, sizeof(nodes));
    nodes[0].shape_idx = 10;
    nodes[0].update_enum = (uint8_t)TA_WS_UPD_REPRESENT_TIME;
    nodes[0].shadow_higher = shadow;
    nodes[0].shadow_n = 1;
    nodes[1].shape_idx = 20;
    nodes[1].update_enum = (uint8_t)TA_WS_UPD_NOOP;

    memset(&scene, 0, sizeof(scene));
    scene.uilo = uilo;
    scene.n_uilo = 2;
    scene.nodes = nodes;
    scene.n_nodes = 2;
    for (d = 0; d < 10; d++) {
        scene.digit_glyph[d] = (unsigned)(d + 1);
    }
    memcpy(scene.clock_hhmmss, "12:34:56", 9);

    {
        ta_ws_update_ctx_t ws;

        memset(&ws, 0, sizeof(ws));
        CHECK(ta_draw_update(&scene, ta_ws_update_node, &ws) == 0);
    }
    CHECK(clock.dirty == 1);
    CHECK(chrome.dirty == 1);
    CHECK(ta_uilo_dirty(uilo[0]) == 1);
    CHECK(ta_uilo_dirty(uilo[1]) == 1);
    CHECK(memcmp(clock_px, clock_px_before, sizeof(clock_px)) == 0);
    CHECK(clock.pixels == clock_px);
    CHECK(clock.n_items == 8);

    /* Title ox = f(now_ms): dirty when ox changes, quiet when same clock. */
    {
        ta_shape_viewport_t title_vp;
        ta_uilayout_t title_uilo[1];
        ta_draw_node_t title_nodes[1];
        ta_draw_scene_t title_scene;
        ta_ws_update_ctx_t ws;
        ta_pack66_t title_px = ta_pack66_rgba(1, 1, 1, 3);

        memset(&title_vp, 0, sizeof(title_vp));
        title_vp.tag = TA_SHAPE_TAG_VIEWPORT;
        title_vp.w = 40;
        title_vp.h = 8;
        title_vp.ox = 0;
        title_vp.pixels = &title_px;
        CHECK(ta_shape_table_set(30, (ta_shape_bitmap_t *)(void *)&title_vp) ==
              0);

        title_uilo[0] = ta_uilo_make(0, 0, 0, 30);
        memset(title_nodes, 0, sizeof(title_nodes));
        title_nodes[0].shape_idx = 30;
        title_nodes[0].update_enum = (uint8_t)TA_WS_UPD_TITLE_SCROLL;

        memset(&title_scene, 0, sizeof(title_scene));
        title_scene.uilo = title_uilo;
        title_scene.n_uilo = 1;
        title_scene.nodes = title_nodes;
        title_scene.n_nodes = 1;

        memset(&ws, 0, sizeof(ws));
        ws.now_ms = 80; /* 80/40 * 2 = ox 4 */
        ws.title_vp = &title_vp;
        ws.title_content_w = 100;
        ws.title_view_w = 40;
        ws.scroll_ms = 40;
        ws.scroll_step_px = 2;
        CHECK(ta_draw_update(&title_scene, ta_ws_update_node, &ws) == 0);
        CHECK(ws.did_title == 1);
        CHECK(title_vp.ox == 4);
        CHECK(title_vp.dirty == 1);

        title_vp.dirty = 0;
        memset(&ws, 0, sizeof(ws));
        ws.now_ms = 80; /* same clock => quiet */
        ws.title_vp = &title_vp;
        ws.title_content_w = 100;
        ws.title_view_w = 40;
        ws.scroll_ms = 40;
        ws.scroll_step_px = 2;
        CHECK(ta_draw_update(&title_scene, ta_ws_update_node, &ws) == 0);
        CHECK(ws.did_title == 0);
        CHECK(title_vp.ox == 4);
        CHECK(title_vp.dirty == 0);
    }

    if (failures != 0) {
        fprintf(stderr, "%d/%d checks failed\n", failures, checks);
        return 1;
    }
    printf("test_draw_update: %d checks ok\n", checks);
    return 0;
}
