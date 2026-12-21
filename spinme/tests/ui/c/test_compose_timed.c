/*
 * SUPERSEDED: runner is tests/ui/py/test_compose_timed.py + build/test_driver.
 * Kept as reference only; not built by make test.
 *
 * Demo + test: harder timed compose via PRODUCT glass only (ta_glass_paint).
 *
 * No parallel blit path. Same seam as uitest / test_disi_glyphs_full:
 *   ta_glass_install_stack -> set_text / set_status / set_title_recolor /
 *   scroll_step -> ta_glass_paint (phase1 + phase2 + push_rect into g_fb).
 *
 * Product TITLE graph nestings (ta_glass_set_title_recolor):
 *   A) TA_GLASS_TITLE_RC_OUTSIDE: recolor(white->red) o viewport o title
 *   B) TA_GLASS_TITLE_RC_INSIDE:  viewport o recolor(white->blue) o title
 * Frames 0..11 use A; 12..23 use B. Both still overlap soft transport ||/>
 * and album one/two/tre on the follow chrome.
 *
 *   - Title scrolls via ta_glass_scroll_step
 *   - Transport SwapShape: pause || vs play > every ICON_PERIOD (set_status)
 *   - Album text: one / two / tre every WORD_PERIOD
 *
 * Artwork: disintegration_360.rgba (only in-tree 360 panel base).
 * Outputs: build/compose_timed/ and /tmp/spinme-compose-timed/.
 * Run: (cd spinme/host && make build/test_compose_timed && ./build/test_compose_timed)
 */
#include "ta_draw_glass.h"
#include "ta_glyph_bin.h"
#include "ta_kv.h"
#include "ta_pack66_png.h"
#include "ta_runtime_cfg.h"
#include "ta_uilayout.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

enum {
    PANEL = 360,
    FRAMES = 24,
    ICON_PERIOD = 3,
    WORD_PERIOD = 2,
    NEST_SWITCH = 12, /* frames 0..11 outside-red; 12..23 inside-blue */
    kTextX = 24,
    kTextY = 96,
    kGap = 4,
    kButtonY = 8,
    kViewW = 312,
    kHitPadX = 12,
    kHitPadY = 6,
    PNG_SCALE = 1
};

#define FW "../firmware/waveshare-knob-touch-lcd-1.8"
#define GLYPHS_PATH FW "/glyphs.bin"
#define BASE_PATH FW "/disintegration_360.rgba"
#define ACTUAL_DIR "build/compose_timed"
#define TMP_DIR "/tmp/spinme-compose-timed"
#define TITLE_ASCII "A Very Long Track Title That Must Scroll Across The Glass"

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

static ta_glyph_bin_t g_gb;
static ta_pack66_t g_base[PANEL * PANEL];
static ta_pack66_t g_fb[PANEL * PANEL];
static const char *k_words[3] = {"one", "two", "tre"};

/* fake_alloc -- Fake alloc.
 * Arguments:
 *   count: in, size_t count
 * Returns: ta_pack66_t *. */
static ta_pack66_t *fake_alloc(size_t count) {
    return (ta_pack66_t *)calloc(count, sizeof(ta_pack66_t));
}

/* fake_push -- Fake push.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 *   px: in, const ta_pack66_t *px
 *   stride_px: in, int stride_px
 * Returns: nothing. */
static void fake_push(int x, int y, int w, int h, const ta_pack66_t *px,
                      int stride_px) {
    ta_pack66_blit_fb(g_fb, PANEL, PANEL, x, y, w, h, px, stride_px);
}

static const ta_glass_backend_t k_be = {fake_alloc, fake_push, NULL, NULL,
                                        NULL};

/* mkdir_p -- Mkdir p.
 * Arguments:
 *   path: in, const char *path
 * Returns: int. */
static int mkdir_p(const char *path) {
    char tmp[256];
    size_t len;
    size_t i;

    if (path == NULL) {
        return -1;
    }
    len = strlen(path);
    if (len == 0 || len >= sizeof(tmp)) {
        return -1;
    }
    memcpy(tmp, path, len + 1);
    for (i = 1; i < len; i++) {
        if (tmp[i] == '/') {
            tmp[i] = '\0';
            (void)mkdir(tmp, 0755);
            tmp[i] = '/';
        }
    }
    (void)mkdir(tmp, 0755);
    return 0;
}

/* band_has_strong_channel -- Band has strong channel.
 * Arguments:
 *   which: in, int which
 * Returns: int. */
static int band_has_strong_channel(int which) {
    int y;
    int x;

    for (y = 0; y < PANEL; y++) {
        for (x = 0; x < PANEL; x++) {
            uint8_t r;
            uint8_t g;
            uint8_t b;
            uint8_t a;

            ta_unpack66(g_fb[(size_t)y * PANEL + (size_t)x], &r, &g, &b, &a);
            if (a == 0) {
                continue;
            }
            if (which == 0 && r > 40 && r > g + 8 && r > b + 8) {
                return 1;
            }
            if (which == 1 && b > 40 && b > r + 8 && b > g + 8) {
                return 1;
            }
        }
    }
    return 0;
}

/* count_diff -- Count diff.
 * Arguments:
 *   a: in, const ta_pack66_t *a
 *   b: in, const ta_pack66_t *b
 * Returns: int. */
static int count_diff(const ta_pack66_t *a, const ta_pack66_t *b) {
    size_t i;
    int n = 0;

    for (i = 0; i < (size_t)PANEL * PANEL; i++) {
        if (a[i] != b[i]) {
            n++;
        }
    }
    return n;
}

/* apply_frame_state -- Apply frame state.
 * Arguments:
 *   t: in, int t
 * Returns: nothing. */
static void apply_frame_state(int t) {
    unsigned word_i = (unsigned)(t / WORD_PERIOD) % 3u;
    uint8_t play = (uint8_t)(((unsigned)(t / ICON_PERIOD) % 2u) == 0u ? 0u
                                                                        : 1u);
    uint8_t nest;
    uint8_t tr;
    uint8_t tg;
    uint8_t tb;

    if (t < NEST_SWITCH) {
        nest = TA_GLASS_TITLE_RC_OUTSIDE;
        tr = 0x3f;
        tg = 0;
        tb = 0;
    } else {
        nest = TA_GLASS_TITLE_RC_INSIDE;
        tr = 0;
        tg = 0;
        tb = 0x3f;
    }
    CHECK(ta_glass_set_title_recolor(nest, 0x3f, 0x3f, 0x3f, tr, tg, tb) == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ALBUM, k_words[word_i]) == 0);
    ta_glass_set_status(42, 42, play, play);
    if (t > 0) {
        (void)ta_glass_scroll_step();
    }
}

/* main -- Main.
 * Arguments: none.
 * Returns: int. */
int main(void) {
    ta_glass_cfg_t cfg;
    int t;
    ta_pack66_t *snap0 = NULL;
    ta_pack66_t *snap_nest = NULL;
    char blank[16];
    char step_buf[16];

    for (t = 0; t < PANEL * PANEL; t++) {
        g_fb[t] = 0;
    }

    ta_shape_table_reset();
    ta_glass_reset();
    ta_kv_reset();
    snprintf(blank, sizeof(blank), "%u", 3600u);
    snprintf(step_buf, sizeof(step_buf), "%u", 2u);
    CHECK(ta_kv_put(TA_KV_KEY_SCREEN_BLANK_S, blank, strlen(blank)) == TA_KV_OK);
    CHECK(ta_kv_put(TA_KV_KEY_SCROLL_STEP, step_buf, strlen(step_buf)) ==
          TA_KV_OK);
    (void)ta_runtime_cfg_load(NULL);

    CHECK(ta_glyph_bin_load(&g_gb, GLYPHS_PATH) == 0);
    CHECK(ta_base_from_rgba_file(g_base, PANEL, PANEL, BASE_PATH) == 0);

    memset(&cfg, 0, sizeof(cfg));
    cfg.panel_w = PANEL;
    cfg.panel_h = PANEL;
    cfg.base_pixels = g_base;
    cfg.glyphs = &g_gb.map;
    cfg.kern_table = g_gb.kern;
    cfg.text_h = g_gb.text_h;
    cfg.view_w = kViewW;
    cfg.hit_pad_x = kHitPadX;
    cfg.hit_pad_y = kHitPadY;
    cfg.text_x = kTextX;
    cfg.text_y = kTextY;
    cfg.gap = kGap;
    cfg.button_y = kButtonY;
    ta_glass_set_backend(&k_be);
    ta_glass_set_cfg(&cfg);
    CHECK(ta_glass_install_stack() == 0);

    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ZONE, "spinme") == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ARTIST, "The Cure") == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ALBUM, "one") == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_TITLE, TITLE_ASCII) == 0);
    ta_glass_set_status(42, 42, 0, 0);

    CHECK(mkdir_p(ACTUAL_DIR) == 0);
    CHECK(mkdir_p(TMP_DIR) == 0);

    snap0 = (ta_pack66_t *)malloc(sizeof(g_fb));
    snap_nest = (ta_pack66_t *)malloc(sizeof(g_fb));
    CHECK(snap0 != NULL && snap_nest != NULL);

    for (t = 0; t < FRAMES; t++) {
        char actual[192];
        char tmppath[192];

        apply_frame_state(t);
        memset(g_fb, 0, sizeof(g_fb));
        CHECK(ta_glass_paint() >= 1);
        snprintf(actual, sizeof(actual), ACTUAL_DIR "/t%02d.png", t);
        snprintf(tmppath, sizeof(tmppath), TMP_DIR "/t%02d.png", t);
        CHECK(ta_pack66_write_png_scaled(actual, PANEL, PANEL, g_fb,
                                         PNG_SCALE) == 0);
        CHECK(ta_pack66_write_png_scaled(tmppath, PANEL, PANEL, g_fb,
                                         PNG_SCALE) == 0);
        if (t == 0) {
            memcpy(snap0, g_fb, sizeof(g_fb));
            CHECK(band_has_strong_channel(0) == 1); /* red outside nest */
            CHECK(ta_glass_title_recolor_nest() == TA_GLASS_TITLE_RC_OUTSIDE);
        }
        if (t == NEST_SWITCH) {
            memcpy(snap_nest, g_fb, sizeof(g_fb));
            CHECK(band_has_strong_channel(1) == 1); /* blue inside nest */
            CHECK(ta_glass_title_recolor_nest() == TA_GLASS_TITLE_RC_INSIDE);
        }
        printf("wrote %s (nest=%u play=%d album=%s)\n", actual,
               (unsigned)ta_glass_title_recolor_nest(), ta_glass_playing(),
               k_words[(t / WORD_PERIOD) % 3]);
    }

    CHECK(count_diff(snap0, g_fb) > 0);
    CHECK(count_diff(snap0, snap_nest) > 0);

    free(snap0);
    free(snap_nest);
    ta_glyph_bin_fini(&g_gb);

    if (failures != 0) {
        fprintf(stderr, "test_compose_timed: %d/%d checks failed\n", failures,
                checks);
        return 1;
    }
    printf("test_compose_timed: %d checks ok (product glass, %d frames)\n",
           checks, FRAMES);
    return 0;
}
