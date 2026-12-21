/*
 * Demo + test: follow glass meta T2B + circle-edge album line.
 *
 * Installs product glass (ta_glass_install_stack), sets zone/artist/album
 * like uitest, paints, then locates the 's' in "Disintegration" via L2R
 * char origins and T2B child oy. Result: top ink of 's' must match bottom
 * ink within RGB tolerance (catches flat-clipped glyph tops).
 *
 * Product paint only (ta_glass_paint). PNGs: build/disi/ and /tmp/spinme-disi/.
 * Run: (cd spinme/host && make build/test_disi_glyphs_full && ./build/test_disi_glyphs_full)
 */
#include "ta_draw_glass.h"
#include "ta_glyph_bin.h"
#include "ta_kv.h"
#include "ta_pack66_png.h"
#include "ta_runtime_cfg.h"
#include "ta_shape_draw.h"
#include "ta_shape_l2r.h"
#include "ta_shape_t2b.h"
#include "ta_uilayout.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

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

#define PANEL 360
#define PNG_SCALE 1
#define FW "../firmware/waveshare-knob-touch-lcd-1.8"
#define GLYPHS_PATH FW "/glyphs.bin"
#define ALBUM "Disintegration"
#define ACTUAL_DIR "build/disi"
#define TMP_DIR "/tmp/spinme-disi"

static const int kTextX = 24;
static const int kTextY = 96;
static const int kGap = 4;
static const int kButtonY = 8;
static const uint16_t kViewW = 312;
static const uint16_t kHitPadX = 12;
static const uint16_t kHitPadY = 6;

static ta_pack66_t g_base[PANEL * PANEL];
static ta_pack66_t g_fb[PANEL * PANEL];
static ta_glyph_bin_t g_gb;
static const ta_pack66_t kBaseInk = /* opaque mid so AA fringes are visible */
    ((ta_pack66_t)0x10) | ((ta_pack66_t)0x18 << 8) | ((ta_pack66_t)0x20 << 16) |
    ((ta_pack66_t)3u << TA_PACK66_A2_SHIFT);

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

/* glyph_ink -- Glyph ink.
 * Arguments:
 *   gpx: in, ta_pack66_t gpx
 * Returns: int. */
static int glyph_ink(ta_pack66_t gpx) {
    uint8_t a = (uint8_t)((gpx >> TA_PACK66_A2_SHIFT) & 3u);

    return gpx != TA_PACK66_TRANSPARENT && a != 0u;
}

/* Horizontal origin of char_index within an L2R (0 = first glyph).
 * Arguments:
 *   l2r: in, const ta_shape_l2r_t *l2r
 *   char_index: in, int char_index
 * Returns: int. */
static int l2r_char_ox(const ta_shape_l2r_t *l2r, int char_index) {
    size_t wi = 0;
        int ox = 0;
    int seen = 0;
    size_t item = 0;

    if (l2r == NULL || l2r->pack == NULL || char_index < 0) {
        return -1;
    }
    for (;;) {
        size_t got = ta_count_shapepack_word_slots(l2r->pack[wi]);
        size_t i;

        if (ta_check_shapepack_word_empty(l2r->pack[wi])) {
            break;
        }
        for (i = 0; i < got; i++) {
            ta_shape_bitmap_t *ch;
            int kern = 0;

            if (ta_get_shapepack_word_index(l2r->pack[wi], (unsigned)i) == 0) {
                continue;
            }
            if (seen == char_index) {
                return ox;
            }
            ch = ta_shape_table_get(ta_get_shapepack_word_index(l2r->pack[wi], (unsigned)i));
            if (ch == NULL || ch->tag != TA_SHAPE_TAG_BITMAP) {
                return -1;
            }
            ox += (int)ch->w;
            if (l2r->kernings != NULL && item < l2r->n_items) {
                kern = (int)l2r->kernings[item];
            }
            ox += kern;
            item++;
            seen++;
        }
        wi++;
    }
    return -1;
}

/* Panel y of T2B child item_index top (0 = first).
 * Arguments:
 *   t2b: in, const ta_shape_t2b_t *t2b
 *   item_index: in, int item_index
 * Returns: int. */
static int t2b_child_oy(const ta_shape_t2b_t *t2b, int item_index) {
    size_t wi = 0;
        int oy = 0;
    int seen = 0;
    size_t item = 0;

    if (t2b == NULL || t2b->pack == NULL || item_index < 0) {
        return -1;
    }
    for (;;) {
        size_t got = ta_count_shapepack_word_slots(t2b->pack[wi]);
        size_t i;

        if (ta_check_shapepack_word_empty(t2b->pack[wi])) {
            break;
        }
        for (i = 0; i < got; i++) {
            ta_shape_bitmap_t *ch;
            int kern = 0;
            int chh;

            if (ta_get_shapepack_word_index(t2b->pack[wi], (unsigned)i) == 0) {
                continue;
            }
            if (seen == item_index) {
                return oy;
            }
            ch = ta_shape_table_get(ta_get_shapepack_word_index(t2b->pack[wi], (unsigned)i));
            if (ch == NULL) {
                return -1;
            }
            if (ch->tag == TA_SHAPE_TAG_L2R) {
                chh = (int)((ta_shape_l2r_t *)(void *)ch)->h;
            } else if (ch->tag == TA_SHAPE_TAG_BITMAP) {
                chh = (int)ch->h;
            } else {
                return -1;
            }
            oy += chh;
            if (t2b->kernings != NULL && item < t2b->n_items) {
                kern = (int)t2b->kernings[item];
            }
            oy += kern;
            item++;
            seen++;
        }
        wi++;
    }
    return -1;
}

/* Max |dr|+|dg|+|db| on 6-bit channels between clipped top and unclipped bottom. */
static const int kRgbTolSum = 8;

/* rgb_abs -- Rgb abs.
 * Arguments:
 *   a: in, int a
 *   b: in, int b
 * Returns: int. */
static int rgb_abs(int a, int b) {
    return a >= b ? a - b : b - a;
}

/* pack66_rgb_near -- Pack66 rgb near.
 * Arguments:
 *   a: in, ta_pack66_t a
 *   b: in, ta_pack66_t b
 *   tol_sum: in, int tol_sum
 * Returns: int. */
static int pack66_rgb_near(ta_pack66_t a, ta_pack66_t b, int tol_sum) {
    uint8_t ar;
    uint8_t ag;
    uint8_t ab;
    uint8_t aa;
    uint8_t br;
    uint8_t bg;
    uint8_t bb;
    uint8_t ba;
    int sum;

    ta_unpack66(a, &ar, &ag, &ab, &aa);
    ta_unpack66(b, &br, &bg, &bb, &ba);
    (void)aa;
    (void)ba;
    sum = rgb_abs((int)ar, (int)br) + rgb_abs((int)ag, (int)bg) +
          rgb_abs((int)ab, (int)bb);
    return sum <= tol_sum;
}

/*
 * Prefer a column with a2==3 ink near both ends of the glyph span so AA
 * fringes do not dominate. Sample the first/last solid a3 rows (not the
 * outermost a1 fringe). Require FB top near FB bottom (clip => base vs ink).

 * Arguments:
 *   glyph: in, const ta_shape_bitmap_t *glyph
 *   ox: in, int ox
 *   oy: in, int oy
 * Returns: int. */
static int s_top_matches_bottom(const ta_shape_bitmap_t *glyph, int ox, int oy) {
    uint16_t gx;
    int best_col = -1;
    int best_span = -1;
    int top_y = -1;
    int bot_y = -1;
    int prefer_solid = 0;
    ta_pack66_t top_px;
    ta_pack66_t bot_px;

    if (glyph == NULL || glyph->pixels == NULL || glyph->h < 2) {
        return -1;
    }
    for (gx = 0; gx < glyph->w; gx++) {
        int first = -1;
        int last = -1;
        int first_solid = -1;
        int last_solid = -1;
        int solid_pair = 0;
        uint16_t gy;

        for (gy = 0; gy < glyph->h; gy++) {
            ta_pack66_t gpx = glyph->pixels[(size_t)gy * glyph->w + gx];
            uint8_t a;

            if (!glyph_ink(gpx)) {
                continue;
            }
            if (first < 0) {
                first = (int)gy;
            }
            last = (int)gy;
            a = (uint8_t)((gpx >> TA_PACK66_A2_SHIFT) & 3u);
            if (a == 3u) {
                if (first_solid < 0) {
                    first_solid = (int)gy;
                }
                last_solid = (int)gy;
            }
        }
        if (first < 0 || last <= first) {
            continue;
        }
        if (first_solid >= 0 && last_solid > first_solid) {
            solid_pair = 1;
            first = first_solid;
            last = last_solid;
        }
        if (solid_pair > prefer_solid ||
            (solid_pair == prefer_solid && (last - first) > best_span)) {
            prefer_solid = solid_pair;
            best_span = last - first;
            best_col = (int)gx;
            top_y = first;
            bot_y = last;
        }
    }
    if (best_col < 0 || top_y < 0 || bot_y < 0 || prefer_solid == 0) {
        return -1;
    }
    {
        int x = ox + best_col;
        int y_top = oy + top_y;
        int y_bot = oy + bot_y;
        uint8_t tr;
        uint8_t tg;
        uint8_t tb;
        uint8_t ta;
        uint8_t br;
        uint8_t bg;
        uint8_t bb;
        uint8_t ba;

        if (x < 0 || x >= PANEL || y_top < 0 || y_bot >= PANEL) {
            fprintf(stderr, "s_top_matches_bottom: oob col=%d top=(%d,%d) "
                            "bot=(%d,%d)\n",
                    best_col, x, y_top, x, y_bot);
            return -1;
        }
        top_px = g_fb[(size_t)y_top * PANEL + (size_t)x];
        bot_px = g_fb[(size_t)y_bot * PANEL + (size_t)x];
        if (!pack66_rgb_near(top_px, bot_px, kRgbTolSum)) {
            ta_unpack66(top_px, &tr, &tg, &tb, &ta);
            ta_unpack66(bot_px, &br, &bg, &bb, &ba);
            fprintf(stderr,
                    "s_top_matches_bottom: col=%d top y=%d rgb=(%u,%u,%u)a%u "
                    "bot y=%d rgb=(%u,%u,%u)a%u tol_sum=%d (oy=%d ox=%d)\n",
                    best_col, y_top, (unsigned)tr, (unsigned)tg, (unsigned)tb,
                    (unsigned)ta, y_bot, (unsigned)br, (unsigned)bg,
                    (unsigned)bb, (unsigned)ba, kRgbTolSum, oy, ox);
            return -1;
        }
    }
    return 0;
}

/* main -- Main.
 * Arguments: none.
 * Returns: int. */
int main(void) {
    ta_glass_cfg_t cfg;
    const ta_follow_chrome_t *chrome;
    ta_shape_t2b_t *meta;
    ta_shape_l2r_t *album_l2r;
    ta_shape_bitmap_t *gs;
    int mx;
    int my;
    int album_oy;
    int line_ox;
    int line_oy;
    int ox_s;
    int char_s;
    size_t i;
    char blank[16];

    for (i = 0; i < (size_t)PANEL * PANEL; i++) {
        g_base[i] = kBaseInk;
        g_fb[i] = kBaseInk;
    }

    ta_shape_table_reset();
    ta_glass_reset();
    ta_kv_reset();
    snprintf(blank, sizeof(blank), "%u", 3600u);
    CHECK(ta_kv_put(TA_KV_KEY_SCREEN_BLANK_S, blank, strlen(blank)) == TA_KV_OK);
    (void)ta_runtime_cfg_load(NULL);

    CHECK(ta_glyph_bin_load(&g_gb, GLYPHS_PATH) == 0);
    CHECK(g_gb.text_h > 0);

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

    /* Match uitest_example / demo: album carries "Disintegration". */
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ZONE, "spinme") == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ARTIST, "The Cure") == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_ALBUM, ALBUM) == 0);
    CHECK(ta_glass_set_text(TA_DRAW_TEXT_TITLE, "A Very Long Track") == 0);
    ta_glass_set_status(TA_GLASS_UNKNOWN, TA_GLASS_UNKNOWN, 0, 0);

    memcpy(g_fb, g_base, sizeof(g_fb));
    CHECK(ta_glass_paint() >= 1);
    CHECK(mkdir_p(ACTUAL_DIR) == 0);
    CHECK(mkdir_p(TMP_DIR) == 0);
    CHECK(ta_pack66_write_png_scaled(ACTUAL_DIR "/panel.png", PANEL, PANEL,
                                     g_fb, PNG_SCALE) == 0);
    CHECK(ta_pack66_write_png_scaled(TMP_DIR "/panel.png", PANEL, PANEL, g_fb,
                                     PNG_SCALE) == 0);
    printf("wrote %s/panel.png and %s/panel.png (product glass)\n", ACTUAL_DIR,
           TMP_DIR);

    chrome = ta_glass_chrome();
    CHECK(chrome != NULL);
    meta = (ta_shape_t2b_t *)(void *)ta_shape_table_get(TA_GLASS_IDX_META_T2B);
    album_l2r = (ta_shape_l2r_t *)(void *)ta_shape_table_get(TA_GLASS_IDX_ALBUM);
    CHECK(meta != NULL && album_l2r != NULL);
    CHECK(album_l2r->tag == TA_SHAPE_TAG_L2R);
    CHECK(album_l2r->n_items == (size_t)strlen(ALBUM));

    mx = ta_uilo_x(chrome->uilo[TA_FOLLOW_ZONE]);
    my = ta_uilo_y(chrome->uilo[TA_FOLLOW_ZONE]);
    album_oy = t2b_child_oy(meta, 2); /* zone, artist, album */
    CHECK(album_oy >= 0);
    line_oy = my + album_oy;
    line_ox = mx + ta_t2b_child_ox(meta, mx, line_oy, (int)album_l2r->w);

    char_s = -1;
    for (i = 0; ALBUM[i] != '\0'; i++) {
        if (ALBUM[i] == 's') {
            char_s = (int)i;
            break;
        }
    }
    CHECK(char_s >= 0);
    ox_s = l2r_char_ox(album_l2r, char_s);
    CHECK(ox_s >= 0);

    {
        unsigned idx_s = g_gb.map.idx[(unsigned)('s' - 32)];

        gs = ta_shape_table_get(idx_s);
        CHECK(gs != NULL);
    }

    /* Top of 's' must be the same color as the bottom of 's'. */
    CHECK(s_top_matches_bottom(gs, line_ox + ox_s, line_oy) == 0);

    ta_glyph_bin_fini(&g_gb);
    if (failures != 0) {
        fprintf(stderr, "test_disi_glyphs_full: %d/%d checks failed\n",
                failures, checks);
        return 1;
    }
    printf("test_disi_glyphs_full: %d checks ok\n", checks);
    return 0;
}
