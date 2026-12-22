/* uitest -- host-side glass capture using the same single-buffer paint path
 * as the device (ta_glass_scroll_step / ta_glass_update / ta_glass_paint).
 *
 * Does not invent a prettier compositor: push_rect blits accumulate into one
 * panel framebuffer exactly as on-device exterior pushes do.
 *
 * Usage (cwd spinme/host, or via host/scripts/uitest):
 *   uitest --spec FILE --from-ms 0 --to-ms 2000 --every-ms 40 --out /tmp/uitest
 *
 * Spec file (key=value, # comments):
 *   title=...
 *   album=...
 *   artist=...
 *   artwork=/path/to/art.rgba   # or .png (calm then pack66, like device)
 * Optional: zone=, volume=, playing=, scroll_ms=, scroll_step=, scale=
 */
#include "ta_artwork.h"
#include "ta_draw_glass.h"
#include "ta_glyph_bin.h"
#include "ta_kv.h"
#include "ta_pack66_png.h"
#include "ta_runtime_cfg.h"
#include "ta_uilayout.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#define PANEL 360
#define FW_DEFAULT "../firmware/waveshare-knob-touch-lcd-1.8"
#define GLYPHS_REL "/glyphs.bin"
#define BASE_REL "/disintegration_360.rgba"
#define TEXT_MAX 256
#define PATH_MAX_UITEST 1024

/* Match ta_glass_device.cpp placements. */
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

static unsigned g_sim_ms;
static unsigned g_scroll_ms = 40;
static unsigned g_scroll_step = 2;
static unsigned g_png_scale = 1;

static char g_title[TEXT_MAX];
static char g_album[TEXT_MAX];
static char g_artist[TEXT_MAX];
static char g_zone[TEXT_MAX] = "spinme";
static char g_artwork[PATH_MAX_UITEST];
static unsigned g_volume = 42;
static unsigned g_playing = 1;

/* fake_alloc -- Fake alloc.
 * Arguments:
 *   count: in, size_t count
 * Returns: ta_pack66_t *. */
static ta_pack66_t *fake_alloc(size_t count) {
    return (ta_pack66_t *)calloc(count, sizeof(ta_pack66_t));
}

/* Device panel: exterior pushes only; never wipe the whole glass.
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

/* fake_clock -- Fake clock.
 * Arguments:
 *   out: out, char out[9]
 * Returns: int. */
static int fake_clock(char out[9]) {
    unsigned s = g_sim_ms / 1000u;

    snprintf(out, 9, "%02u:%02u:%02u", (s / 3600u) % 100u, (s / 60u) % 60u,
             s % 60u);
    return 0;
}

/* fake_now_ms -- Fake now ms.
 * Arguments: none.
 * Returns: uint64_t. */
static uint64_t fake_now_ms(void) {
    return (uint64_t)g_sim_ms;
}

static const ta_glass_backend_t k_be = {fake_alloc, fake_push, NULL, fake_clock,
                                        fake_now_ms};

/* ends_with_ci -- Ends with ci.
 * Arguments:
 *   path: in, const char *path
 *   suf: in, const char *suf
 * Returns: int. */
static int ends_with_ci(const char *path, const char *suf) {
    size_t n;
    size_t m;
    size_t i;

    if (path == NULL || suf == NULL) {
        return 0;
    }
    n = strlen(path);
    m = strlen(suf);
    if (m > n) {
        return 0;
    }
    for (i = 0; i < m; i++) {
        char a = path[n - m + i];
        char b = suf[i];
        if (a >= 'A' && a <= 'Z') {
            a = (char)(a - 'A' + 'a');
        }
        if (b >= 'A' && b <= 'Z') {
            b = (char)(b - 'A' + 'a');
        }
        if (a != b) {
            return 0;
        }
    }
    return 1;
}

/* trim_inplace -- Trim inplace.
 * Arguments:
 *   s: inout, char *s
 * Returns: nothing. */
static void trim_inplace(char *s) {
    char *e;
    char *p = s;

    while (*p == ' ' || *p == '\t') {
        p++;
    }
    if (p != s) {
        memmove(s, p, strlen(p) + 1u);
    }
    e = s + strlen(s);
    while (e > s && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\r' ||
                     e[-1] == '\n')) {
        e--;
        *e = '\0';
    }
}

/* mkdir_p -- Mkdir p.
 * Arguments:
 *   path: in, const char *path
 * Returns: int. */
static int mkdir_p(const char *path) {
    char tmp[PATH_MAX_UITEST];
    size_t len;
    size_t i;

    if (path == NULL || path[0] == '\0') {
        return -1;
    }
    len = strlen(path);
    if (len >= sizeof(tmp)) {
        return -1;
    }
    memcpy(tmp, path, len + 1u);
    for (i = 1; i < len; i++) {
        if (tmp[i] != '/') {
            continue;
        }
        tmp[i] = '\0';
        if (tmp[0] != '\0' && mkdir(tmp, 0755) != 0 && errno != EEXIST) {
            return -1;
        }
        tmp[i] = '/';
    }
    if (mkdir(tmp, 0755) != 0 && errno != EEXIST) {
        return -1;
    }
    return 0;
}

/* dirname_of -- Dirname of.
 * Arguments:
 *   path: in, const char *path
 *   out: out, char *out
 *   out_cap: in, size_t out_cap
 * Returns: nothing. */
static void dirname_of(const char *path, char *out, size_t out_cap) {
    const char *slash;
    size_t n;

    if (out_cap == 0) {
        return;
    }
    out[0] = '\0';
    if (path == NULL) {
        return;
    }
    slash = strrchr(path, '/');
    if (slash == NULL) {
        snprintf(out, out_cap, ".");
        return;
    }
    n = (size_t)(slash - path);
    if (n == 0) {
        snprintf(out, out_cap, "/");
        return;
    }
    if (n >= out_cap) {
        n = out_cap - 1u;
    }
    memcpy(out, path, n);
    out[n] = '\0';
}

/* resolve_path -- Resolve path.
 * Arguments:
 *   spec_dir: in, const char *spec_dir
 *   in: in, const char *in
 *   out: out, char *out
 *   out_cap: in, size_t out_cap
 * Returns: nothing. */
static void resolve_path(const char *spec_dir, const char *in, char *out,
                         size_t out_cap) {
    if (in == NULL || in[0] == '\0') {
        out[0] = '\0';
        return;
    }
    if (in[0] == '/') {
        snprintf(out, out_cap, "%s", in);
        return;
    }
    snprintf(out, out_cap, "%s/%s", spec_dir, in);
}

/* pack_rgba_to_base -- Pack rgba to base.
 * Arguments:
 *   rgba: in, const uint8_t *rgba
 * Returns: int. */
static int pack_rgba_to_base(const uint8_t *rgba) {
    size_t k;

    for (k = 0; k < (size_t)PANEL * (size_t)PANEL; k++) {
        const uint8_t *p = rgba + k * 4u;

        /* Same as ta_glass_device_base_from_rgba: opaque base, ignore a. */
        g_base[k] = ta_pack66_rgba((uint8_t)(p[0] >> 2), (uint8_t)(p[1] >> 2),
                                   (uint8_t)(p[2] >> 2), 3);
    }
    return 0;
}

/* load_artwork_png -- Load artwork png.
 * Arguments:
 *   path: in, const char *path
 * Returns: int. */
static int load_artwork_png(const char *path) {
    uint16_t w = 0;
    uint16_t h = 0;
    uint8_t *rgb = NULL;
    uint8_t *rgba = NULL;
    size_t n;
    size_t i;
    int rc = -1;

    if (ta_pack66_read_png_rgb(path, &w, &h, &rgb) != 0 || rgb == NULL) {
        fprintf(stderr, "uitest: cannot read png %s\n", path);
        return -1;
    }
    n = (size_t)PANEL * (size_t)PANEL * 4u;
    rgba = (uint8_t *)malloc(n);
    if (rgba == NULL) {
        free(rgb);
        return -1;
    }
    if (w == PANEL && h == PANEL) {
        for (i = 0; i < (size_t)PANEL * (size_t)PANEL; i++) {
            rgba[i * 4u + 0u] = rgb[i * 3u + 0u];
            rgba[i * 4u + 1u] = rgb[i * 3u + 1u];
            rgba[i * 4u + 2u] = rgb[i * 3u + 2u];
            rgba[i * 4u + 3u] = 255;
        }
    } else {
        uint8_t *src_rgba;
        size_t sn = (size_t)w * (size_t)h * 4u;

        src_rgba = (uint8_t *)malloc(sn);
        if (src_rgba == NULL) {
            free(rgb);
            free(rgba);
            return -1;
        }
        for (i = 0; i < (size_t)w * (size_t)h; i++) {
            src_rgba[i * 4u + 0u] = rgb[i * 3u + 0u];
            src_rgba[i * 4u + 1u] = rgb[i * 3u + 1u];
            src_rgba[i * 4u + 2u] = rgb[i * 3u + 2u];
            src_rgba[i * 4u + 3u] = 255;
        }
        /* Device JPEG path scales to panel then calm; host PNG mirrors that. */
        if (ta_artwork_box_down(src_rgba, w, h, rgba, PANEL, PANEL) != 0) {
            fprintf(stderr, "uitest: box_down %ux%u -> %u failed\n",
                    (unsigned)w, (unsigned)h, PANEL);
            free(src_rgba);
            free(rgb);
            free(rgba);
            return -1;
        }
        free(src_rgba);
    }
    free(rgb);
    ta_artwork_calm_rgba(rgba, PANEL, PANEL);
    rc = pack_rgba_to_base(rgba);
    free(rgba);
    return rc;
}

/* load_artwork -- Load artwork.
 * Arguments:
 *   path: in, const char *path
 * Returns: int. */
static int load_artwork(const char *path) {
    if (path == NULL || path[0] == '\0') {
        return -1;
    }
    if (ends_with_ci(path, ".rgba")) {
        if (ta_base_from_rgba_file(g_base, PANEL, PANEL, path) != 0) {
            fprintf(stderr, "uitest: cannot read rgba %s\n", path);
            return -1;
        }
        return 0;
    }
    if (ends_with_ci(path, ".png")) {
        return load_artwork_png(path);
    }
    fprintf(stderr, "uitest: artwork must be .rgba or .png: %s\n", path);
    return -1;
}

/* parse_spec -- Parse spec.
 * Arguments:
 *   path: in, const char *path
 * Returns: int. */
static int parse_spec(const char *path) {
    FILE *fp;
    char line[PATH_MAX_UITEST + 64];
    char spec_dir[PATH_MAX_UITEST];
    char art_in[PATH_MAX_UITEST];

    art_in[0] = '\0';
    g_title[0] = '\0';
    g_album[0] = '\0';
    g_artist[0] = '\0';
    g_artwork[0] = '\0';

    dirname_of(path, spec_dir, sizeof(spec_dir));
    fp = fopen(path, "r");
    if (fp == NULL) {
        fprintf(stderr, "uitest: open spec %s: %s\n", path, strerror(errno));
        return -1;
    }
    while (fgets(line, sizeof(line), fp) != NULL) {
        char *eq;
        char *key;
        char *val;

        trim_inplace(line);
        if (line[0] == '\0' || line[0] == '#') {
            continue;
        }
        eq = strchr(line, '=');
        if (eq == NULL) {
            fprintf(stderr, "uitest: bad spec line (need key=value): %s\n",
                    line);
            fclose(fp);
            return -1;
        }
        *eq = '\0';
        key = line;
        val = eq + 1;
        trim_inplace(key);
        trim_inplace(val);
        if (strcmp(key, "title") == 0 || strcmp(key, "song") == 0 ||
            strcmp(key, "song_name") == 0) {
            snprintf(g_title, sizeof(g_title), "%s", val);
        } else if (strcmp(key, "album") == 0) {
            snprintf(g_album, sizeof(g_album), "%s", val);
        } else if (strcmp(key, "artist") == 0) {
            snprintf(g_artist, sizeof(g_artist), "%s", val);
        } else if (strcmp(key, "artwork") == 0) {
            snprintf(art_in, sizeof(art_in), "%s", val);
        } else if (strcmp(key, "zone") == 0) {
            snprintf(g_zone, sizeof(g_zone), "%s", val);
        } else if (strcmp(key, "volume") == 0) {
            g_volume = (unsigned)atoi(val);
        } else if (strcmp(key, "playing") == 0) {
            g_playing = (unsigned)atoi(val) ? 1u : 0u;
        } else if (strcmp(key, "scroll_ms") == 0) {
            g_scroll_ms = (unsigned)atoi(val);
        } else if (strcmp(key, "scroll_step") == 0) {
            g_scroll_step = (unsigned)atoi(val);
        } else if (strcmp(key, "scale") == 0) {
            g_png_scale = (unsigned)atoi(val);
            if (g_png_scale == 0u) {
                g_png_scale = 1u;
            }
        } else {
            fprintf(stderr, "uitest: unknown spec key %s\n", key);
            fclose(fp);
            return -1;
        }
    }
    fclose(fp);
    if (g_title[0] == '\0' || art_in[0] == '\0') {
        fprintf(stderr, "uitest: spec needs title= and artwork=\n");
        return -1;
    }
    resolve_path(spec_dir, art_in, g_artwork, sizeof(g_artwork));
    return 0;
}

/* usage -- Usage.
 * Arguments:
 *   argv0: in, const char *argv0
 * Returns: nothing. */
static void usage(const char *argv0) {
    fprintf(stderr,
            "Usage: %s --spec FILE [--from-ms N] [--to-ms N] [--every-ms N]\n"
            "          [--out DIR] [--fw DIR] [--scale N]\n"
            "\n"
            "Renders follow-glass frames via ta_glass_* (device paint path)\n"
            "into DIR/tXXXXXXXX.png (ms). Single panel buffer; no wipe between\n"
            "paints. scroll cadence defaults to title_scroll_ms (40).\n",
            argv0);
}

/* write_frame -- Write frame.
 * Arguments:
 *   out_dir: in, const char *out_dir
 *   ms: in, unsigned ms
 * Returns: int. */
static int write_frame(const char *out_dir, unsigned ms) {
    char path[PATH_MAX_UITEST];

    snprintf(path, sizeof(path), "%s/t%08u.png", out_dir, ms);
    if (ta_pack66_write_png_scaled(path, PANEL, PANEL, g_fb, g_png_scale) !=
        0) {
        fprintf(stderr, "uitest: write failed %s\n", path);
        return -1;
    }
    printf("%s\n", path);
    return 0;
}

/* Mirror Draw handlers: scroll_step then paint; update then paint.
 * Arguments: none.
 * Returns: nothing. */
static void apply_scroll(void) {
    if (ta_glass_scroll_step() > 0) {
        (void)ta_glass_paint();
    }
}

/* apply_update -- Apply update.
 * Arguments: none.
 * Returns: nothing. */
static void apply_update(void) {
    (void)ta_glass_update();
    (void)ta_glass_paint();
}

/* run -- Run.
 * Arguments:
 *   out_dir: in, const char *out_dir
 *   from_ms: in, unsigned from_ms
 *   to_ms: in, unsigned to_ms
 *   every_ms: in, unsigned every_ms
 * Returns: int. */
static int run(const char *out_dir, unsigned from_ms, unsigned to_ms,
               unsigned every_ms) {
    unsigned next_scroll;
    unsigned next_update;
    unsigned sample;
    unsigned frames = 0;

    if (every_ms == 0u) {
        fprintf(stderr, "uitest: --every-ms must be > 0\n");
        return -1;
    }
    if (to_ms < from_ms) {
        fprintf(stderr, "uitest: --to-ms < --from-ms\n");
        return -1;
    }
    if (g_scroll_ms == 0u) {
        g_scroll_ms = 40u;
    }

    next_scroll = g_scroll_ms;
    next_update = 1000u;
    g_sim_ms = 0;

    /* t=0: stack installed and painted once (device boot paint). */
    if (from_ms == 0u) {
        if (write_frame(out_dir, 0) != 0) {
            return -1;
        }
        frames++;
    }

    for (sample = (from_ms == 0u) ? every_ms : from_ms; sample <= to_ms;
         sample += every_ms) {
        while (next_scroll <= sample || next_update <= sample) {
            if (next_scroll <= next_update && next_scroll <= sample) {
                g_sim_ms = next_scroll;
                apply_scroll();
                next_scroll += g_scroll_ms;
            } else if (next_update <= sample) {
                g_sim_ms = next_update;
                apply_update();
                next_update += 1000u;
            } else {
                break;
            }
        }
        g_sim_ms = sample;
        if (write_frame(out_dir, sample) != 0) {
            return -1;
        }
        frames++;
        if (sample + every_ms < sample) {
            break; /* overflow */
        }
    }
    fprintf(stderr, "uitest: %u frame(s) -> %s\n", frames, out_dir);
    return 0;
}

/* main -- Main.
 * Arguments:
 *   argc: in, int argc
 *   argv: inout, char **argv
 * Returns: int. */
int main(int argc, char **argv) {
    const char *spec = NULL;
    const char *out_dir = "/tmp/spinme-uitest";
    const char *fw = FW_DEFAULT;
    unsigned from_ms = 0;
    unsigned to_ms = 2000;
    unsigned every_ms = 40;
    char glyphs[PATH_MAX_UITEST];
    char fallback_art[PATH_MAX_UITEST];
    ta_glass_cfg_t cfg;
    char step_buf[16];
    char blank_buf[16];
    int i;

    for (i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--spec") == 0 && i + 1 < argc) {
            spec = argv[++i];
        } else if (strcmp(argv[i], "--out") == 0 && i + 1 < argc) {
            out_dir = argv[++i];
        } else if (strcmp(argv[i], "--fw") == 0 && i + 1 < argc) {
            fw = argv[++i];
        } else if (strcmp(argv[i], "--from-ms") == 0 && i + 1 < argc) {
            from_ms = (unsigned)atoi(argv[++i]);
        } else if (strcmp(argv[i], "--to-ms") == 0 && i + 1 < argc) {
            to_ms = (unsigned)atoi(argv[++i]);
        } else if (strcmp(argv[i], "--every-ms") == 0 && i + 1 < argc) {
            every_ms = (unsigned)atoi(argv[++i]);
        } else if (strcmp(argv[i], "--scale") == 0 && i + 1 < argc) {
            g_png_scale = (unsigned)atoi(argv[++i]);
            if (g_png_scale == 0u) {
                g_png_scale = 1u;
            }
        } else if (strcmp(argv[i], "-h") == 0 ||
                   strcmp(argv[i], "--help") == 0) {
            usage(argv[0]);
            return 0;
        } else {
            fprintf(stderr, "uitest: unknown arg %s\n", argv[i]);
            usage(argv[0]);
            return 1;
        }
    }
    if (spec == NULL) {
        usage(argv[0]);
        return 1;
    }
    if (parse_spec(spec) != 0) {
        return 1;
    }

    snprintf(glyphs, sizeof(glyphs), "%s%s", fw, GLYPHS_REL);
    snprintf(fallback_art, sizeof(fallback_art), "%s%s", fw, BASE_REL);

    ta_shape_table_reset();
    ta_glass_reset();
    ta_kv_reset();
    /* Avoid idle blank during long captures. */
    snprintf(blank_buf, sizeof(blank_buf), "%u", 3600u); /* cfg max */
    snprintf(step_buf, sizeof(step_buf), "%u", g_scroll_step);
    if (ta_kv_put(TA_KV_KEY_SCREEN_BLANK_S, blank_buf, strlen(blank_buf)) !=
            TA_KV_OK ||
        ta_kv_put(TA_KV_KEY_SCROLL_STEP, step_buf, strlen(step_buf)) !=
            TA_KV_OK) {
        fprintf(stderr, "uitest: kv seed failed\n");
        return 1;
    }
    (void)ta_runtime_cfg_load(NULL);

    if (ta_glyph_bin_load(&g_gb, glyphs) != 0) {
        fprintf(stderr, "uitest: glyphs load failed (%s); run from spinme/host\n",
                glyphs);
        return 1;
    }
    if (load_artwork(g_artwork) != 0) {
        fprintf(stderr, "uitest: trying fallback %s\n", fallback_art);
        if (ta_base_from_rgba_file(g_base, PANEL, PANEL, fallback_art) != 0) {
            ta_glyph_bin_fini(&g_gb);
            return 1;
        }
    }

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
    if (ta_glass_install_stack() != 0) {
        fprintf(stderr, "uitest: install_stack failed\n");
        ta_glyph_bin_fini(&g_gb);
        return 1;
    }

    (void)ta_glass_set_text(TA_DRAW_TEXT_ZONE, g_zone);
    (void)ta_glass_set_text(TA_DRAW_TEXT_ARTIST, g_artist);
    (void)ta_glass_set_text(TA_DRAW_TEXT_ALBUM, g_album);
    (void)ta_glass_set_text(TA_DRAW_TEXT_TITLE, g_title);
    {
        uint8_t vol = (uint8_t)(g_volume > 100u ? 100u : g_volume);
        uint8_t play = (uint8_t)(g_playing ? 1u : 0u);

        ta_glass_set_status(vol, vol, play, play);
    }

    /* Start with an empty panel; first paint pushes exteriors (device-like). */
    memset(g_fb, 0, sizeof(g_fb));
    if (ta_glass_paint() < 0) {
        fprintf(stderr, "uitest: initial paint failed\n");
        ta_glyph_bin_fini(&g_gb);
        return 1;
    }

    if (mkdir_p(out_dir) != 0) {
        fprintf(stderr, "uitest: mkdir %s: %s\n", out_dir, strerror(errno));
        ta_glyph_bin_fini(&g_gb);
        return 1;
    }
    if (run(out_dir, from_ms, to_ms, every_ms) != 0) {
        ta_glyph_bin_fini(&g_gb);
        return 1;
    }
    ta_glyph_bin_fini(&g_gb);
    return 0;
}
