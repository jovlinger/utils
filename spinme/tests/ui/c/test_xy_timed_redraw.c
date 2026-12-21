/*
 * SUPERSEDED: runner is tests/ui/py/test_xy_timed_redraw.py + build/test_driver.
 * Kept as reference only; not built by make test.
 *
 * Demo + test: timed redraw via PRODUCT glass only (ta_glass_paint).
 *
 * No XY/RLC DIY paint. Same seam as uitest / test_compose_timed /
 * test_disi_glyphs_full:
 *   ta_glass_install_stack -> set_text / set_status -> ta_glass_paint
 *   (phase1 + phase2 + push_rect into g_fb).
 *
 * Frames 0..9 on Disintegration art:
 *   - Static under soft transport: zone "4", artist "k" (unchanged).
 *   - Timed under soft transport: album digit "0".."9".
 *   - Soft veil: settled transport chrome (a2=2) over follow text.
 *   - Timed over soft transport: title letter "a".."j" (single-glyph titles).
 *
 * Goldens: screenshots/xy_timed/t00.png .. t09.png (bit-identical PNG).
 * REGEN_XY_TIMED=1 rewrites goldens after intentional UI change.
 * Run: (cd spinme/host && make build/test_xy_timed_redraw && ./build/test_xy_timed_redraw)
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
    TIMES = 10,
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
#define GOLDEN_DIR "../screenshots/xy_timed"
#define ACTUAL_DIR "build/xy_timed"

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

/* Bit-identical file compare (PNG bytes). Returns 0 if equal.
 * Arguments:
 *   a: in, const char *a
 *   b: in, const char *b
 * Returns: int. */
static int files_bit_identical(const char *a, const char *b) {
    FILE *fa;
    FILE *fb;
    uint8_t ba[4096];
    uint8_t bb[4096];

    fa = fopen(a, "rb");
    fb = fopen(b, "rb");
    if (fa == NULL || fb == NULL) {
        if (fa) {
            fclose(fa);
        }
        if (fb) {
            fclose(fb);
        }
        return -1;
    }
    for (;;) {
        size_t na = fread(ba, 1, sizeof(ba), fa);
        size_t nb = fread(bb, 1, sizeof(bb), fb);
        if (na != nb || memcmp(ba, bb, na) != 0) {
            fclose(fa);
            fclose(fb);
            return -1;
        }
        if (na == 0) {
            break;
        }
    }
    fclose(fa);
    fclose(fb);
    return 0;
}

/* copy_file -- Copy file.
 * Arguments:
 *   src: in, const char *src
 *   dst: in, const char *dst
 * Returns: int. */
static int copy_file(const char *src, const char *dst) {
    FILE *in = fopen(src, "rb");
    FILE *out = fopen(dst, "wb");
    char buf[4096];
    size_t n;

    if (in == NULL || out == NULL) {
        if (in) {
            fclose(in);
        }
        if (out) {
            fclose(out);
        }
        return -1;
    }
    while ((n = fread(buf, 1, sizeof(buf), in)) > 0) {
        if (fwrite(buf, 1, n, out) != n) {
            fclose(in);
            fclose(out);
            return -1;
        }
    }
    fclose(in);
    fclose(out);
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

/* count_nonzero_band -- Count nonzero band.
 * Arguments:
 *   x0: in, int x0
 *   y0: in, int y0
 *   x1: in, int x1
 *   y1: in, int y1
 * Returns: int. */
static int count_nonzero_band(int x0, int y0, int x1, int y1) {
    int y;
    int x;
    int n = 0;

    for (y = y0; y < y1; y++) {
        for (x = x0; x < x1; x++) {
            if (x < 0 || y < 0 || x >= PANEL || y >= PANEL) {
                continue;
            }
            if (g_fb[(size_t)y * PANEL + (size_t)x] != 0) {
                n++;
            }
        }
    }
    return n;
}

/* apply_frame -- Apply frame.
 * Arguments:
 *   t: in, int t
 * Returns: nothing. */
static void apply_frame(int t) {
    char digit[2];
    char letter[2];

    digit[0] = (char)('0' + t);
    digit[1] = '\0';
    letter[0] = (char)('a' + t);
    letter[1] = '\0';
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ALBUM, digit) == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_TITLE, letter) == 0);
    /* Settled play glyph: soft a2=2 over follow text (product veil). */
    ta_glass_set_status(42, 42, 1, 1);
}

/* main -- Main.
 * Arguments: none.
 * Returns: int. */
int main(void) {
    ta_glass_cfg_t cfg;
    int t;
    ta_pack66_t *snap0 = NULL;
    ta_pack66_t *snap9 = NULL;
    char blank[16];
    char step_buf[16];
    const int regen = (getenv("REGEN_XY_TIMED") != NULL);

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

    /* Static under soft transport: digit 4 + letter k. */
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ZONE, "4") == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ARTIST, "k") == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ALBUM, "0") == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_TITLE, "a") == 0);
    ta_glass_set_status(42, 42, 1, 1);

    CHECK(mkdir_p(ACTUAL_DIR) == 0);
    CHECK(mkdir_p(GOLDEN_DIR) == 0);

    snap0 = (ta_pack66_t *)malloc(sizeof(g_fb));
    snap9 = (ta_pack66_t *)malloc(sizeof(g_fb));
    CHECK(snap0 != NULL && snap9 != NULL);

    for (t = 0; t < TIMES; t++) {
        char actual[192];
        char golden[192];

        apply_frame(t);
        memset(g_fb, 0, sizeof(g_fb));
        CHECK(ta_glass_paint() >= 1);

        /* Meta/title bands must carry ink (product paint landed). */
        CHECK(count_nonzero_band(kTextX, kTextY, kTextX + kViewW,
                                 kTextY + 4 * (int)g_gb.text_h + 4 * kGap) >
              0);

        snprintf(actual, sizeof(actual), ACTUAL_DIR "/t%02d.png", t);
        snprintf(golden, sizeof(golden), GOLDEN_DIR "/t%02d.png", t);
        CHECK(ta_pack66_write_png_scaled(actual, PANEL, PANEL, g_fb,
                                         PNG_SCALE) == 0);
        if (regen) {
            CHECK(copy_file(actual, golden) == 0);
            printf("regen %s\n", golden);
        } else if (files_bit_identical(actual, golden) == 0) {
            checks++;
            printf("bit-identical %s\n", golden);
        } else {
            checks++;
            failures++;
            fprintf(stderr, "%s:%d: PNG not bit-identical: %s vs %s\n",
                    __FILE__, __LINE__, actual, golden);
        }

        if (t == 0) {
            memcpy(snap0, g_fb, sizeof(g_fb));
        }
        if (t == TIMES - 1) {
            memcpy(snap9, g_fb, sizeof(g_fb));
        }
        printf("wrote %s (album=%c title=%c)\n", actual, (char)('0' + t),
               (char)('a' + t));
    }

    /* Timed album/title change frames; static zone/artist still present. */
    CHECK(count_diff(snap0, snap9) > 0);

    free(snap0);
    free(snap9);
    ta_glyph_bin_fini(&g_gb);

    if (failures != 0) {
        fprintf(stderr, "test_xy_timed_redraw: %d/%d checks failed\n", failures,
                checks);
        return 1;
    }
    printf("test_xy_timed_redraw: %d checks ok (product glass, %d frames)\n",
           checks, TIMES);
    return 0;
}
