/*
 * test_driver -- host-only product glass stack for UI tests (not firmware).
 *
 * C owns install / mutate / paint. Python (or a human) owns the test script:
 *   send commands on stdin; each `snap` writes a PNG and prints its absolute
 *   path on stdout (one line). Logs and OK/ERR/RESULT lines go to stderr.
 *
 * Usage (cwd spinme/host):
 *   ./build/test_driver [--out DIR] [--fw DIR] [--scale N] [--artwork PATH]
 *
 * Commands (one per line; # comments; blank ignored):
 *   set ZONE|ARTIST|ALBUM|TITLE <text...>
 *   status <vol> <desired> <playing> <playing_polled>
 *   recolor OFF
 *   recolor OUTSIDE|INSIDE <fr> <fg> <fb> <tr> <tg> <tb>
 *   clear                 wipe host framebuffer (golden screenshot mode)
 *   paint                 ta_glass_paint
 *   clock <ms>            inject millis (epoch or test origin); no paint
 *   update                ta_glass_update: recompute ox/clock from clock
 *                         OK update title=0|1 clock=0|1 (dirty => repaint)
 *   snap <rel-or-abs.png> write PNG under --out if relative; print abs path
 *   probe-red | probe-blue
 *                         RESULT strong=0|1 on stderr (compose nest check)
 *   nest                  RESULT nest=0|1|2 on stderr
 *   quit | exit
 */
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
#include <unistd.h>

enum {
    PANEL = 360,
    kTextX = 24,
    kTextY = 96,
    kGap = 4,
    kButtonY = 8,
    kViewW = 312,
    kHitPadX = 12,
    kHitPadY = 6,
    PATH_MAX_G = 1024,
    LINE_MAX_G = 2048
};

#define FW_DEFAULT "../firmware/waveshare-knob-touch-lcd-1.8"
#define GLYPHS_REL "/glyphs.bin"
#define BASE_REL "/disintegration_360.rgba"

static ta_pack66_t g_base[PANEL * PANEL];
static ta_pack66_t g_fb[PANEL * PANEL];
static ta_glyph_bin_t g_gb;
static unsigned g_png_scale = 1;
static char g_out_dir[PATH_MAX_G] = "build/test_driver";
static char g_fw[PATH_MAX_G] = FW_DEFAULT;
static char g_artwork[PATH_MAX_G];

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

/* Host tests inject millis via `clock`; no wall-clock backend. */
static const ta_glass_backend_t k_be = {fake_alloc, fake_push, NULL, NULL,
                                        NULL};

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
    char tmp[PATH_MAX_G];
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

/* abs_path -- Abs path.
 * Arguments:
 *   in: in, const char *in
 *   out: out, char *out
 *   out_cap: in, size_t out_cap
 * Returns: int. */
static int abs_path(const char *in, char *out, size_t out_cap) {
    char cwd[PATH_MAX_G];

    if (in == NULL || out == NULL || out_cap == 0) {
        return -1;
    }
    if (in[0] == '/') {
        snprintf(out, out_cap, "%s", in);
        return 0;
    }
    if (getcwd(cwd, sizeof(cwd)) == NULL) {
        return -1;
    }
    snprintf(out, out_cap, "%s/%s", cwd, in);
    return 0;
}

/* resolve_snap_path -- Resolve snap path.
 * Arguments:
 *   arg: in, const char *arg
 *   out: out, char *out
 *   out_cap: in, size_t out_cap
 * Returns: int. */
static int resolve_snap_path(const char *arg, char *out, size_t out_cap) {
    char joined[PATH_MAX_G];

    if (arg == NULL || arg[0] == '\0') {
        return -1;
    }
    if (arg[0] == '/') {
        snprintf(joined, sizeof(joined), "%s", arg);
    } else {
        snprintf(joined, sizeof(joined), "%s/%s", g_out_dir, arg);
    }
    return abs_path(joined, out, out_cap);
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

/* parse_field -- Parse field.
 * Arguments:
 *   name: in, const char *name
 *   out: out, uint8_t *out
 * Returns: int. */
static int parse_field(const char *name, uint8_t *out) {
    if (strcmp(name, "ZONE") == 0) {
        *out = TA_DRAW_TEXT_ZONE;
        return 0;
    }
    if (strcmp(name, "ARTIST") == 0) {
        *out = TA_DRAW_TEXT_ARTIST;
        return 0;
    }
    if (strcmp(name, "ALBUM") == 0) {
        *out = TA_DRAW_TEXT_ALBUM;
        return 0;
    }
    if (strcmp(name, "TITLE") == 0) {
        *out = TA_DRAW_TEXT_TITLE;
        return 0;
    }
    return -1;
}

/* boot -- Boot.
 * Arguments: none.
 * Returns: int. */
static int boot(void) {
    char glyphs[PATH_MAX_G];
    char base_path[PATH_MAX_G];
    ta_glass_cfg_t cfg;
    char blank[16];
    char step_buf[16];
    const char *art;

    snprintf(glyphs, sizeof(glyphs), "%s%s", g_fw, GLYPHS_REL);
    snprintf(base_path, sizeof(base_path), "%s%s", g_fw, BASE_REL);
    art = (g_artwork[0] != '\0') ? g_artwork : base_path;

    memset(g_fb, 0, sizeof(g_fb));
    ta_shape_table_reset();
    ta_glass_reset();
    ta_kv_reset();
    snprintf(blank, sizeof(blank), "%u", 3600u);
    snprintf(step_buf, sizeof(step_buf), "%u", 2u);
    if (ta_kv_put(TA_KV_KEY_SCREEN_BLANK_S, blank, strlen(blank)) != TA_KV_OK ||
        ta_kv_put(TA_KV_KEY_SCROLL_STEP, step_buf, strlen(step_buf)) !=
            TA_KV_OK) {
        fprintf(stderr, "ERR kv seed\n");
        return -1;
    }
    (void)ta_runtime_cfg_load(NULL);

    if (ta_glyph_bin_load(&g_gb, glyphs) != 0) {
        fprintf(stderr, "ERR glyphs %s\n", glyphs);
        return -1;
    }
    if (ta_base_from_rgba_file(g_base, PANEL, PANEL, art) != 0) {
        fprintf(stderr, "ERR artwork %s\n", art);
        ta_glyph_bin_fini(&g_gb);
        return -1;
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
        fprintf(stderr, "ERR install_stack\n");
        ta_glyph_bin_fini(&g_gb);
        return -1;
    }
    if (mkdir_p(g_out_dir) != 0) {
        fprintf(stderr, "ERR mkdir %s\n", g_out_dir);
        ta_glyph_bin_fini(&g_gb);
        return -1;
    }
    return 0;
}

/* cmd_set -- Cmd set.
 * Arguments:
 *   rest: inout, char *rest
 * Returns: int. */
static int cmd_set(char *rest) {
    char field[32];
    uint8_t id;
    char *text;

    if (sscanf(rest, "%31s", field) != 1) {
        fprintf(stderr, "ERR set usage\n");
        return -1;
    }
    text = rest + strlen(field);
    while (*text == ' ' || *text == '\t') {
        text++;
    }
    if (parse_field(field, &id) != 0) {
        fprintf(stderr, "ERR set field %s\n", field);
        return -1;
    }
    if (ta_glass_set_text(id, text) != 0) {
        fprintf(stderr, "ERR set_text\n");
        return -1;
    }
    fprintf(stderr, "OK set %s\n", field);
    return 0;
}

/* cmd_status -- Cmd status.
 * Arguments:
 *   rest: inout, char *rest
 * Returns: int. */
static int cmd_status(char *rest) {
    unsigned vol;
    unsigned desired;
    unsigned playing;
    unsigned polled;

    if (sscanf(rest, "%u %u %u %u", &vol, &desired, &playing, &polled) != 4) {
        fprintf(stderr, "ERR status usage\n");
        return -1;
    }
    ta_glass_set_status((uint8_t)vol, (uint8_t)desired, (uint8_t)playing,
                        (uint8_t)polled);
    fprintf(stderr, "OK status\n");
    return 0;
}

/* cmd_recolor -- Cmd recolor.
 * Arguments:
 *   rest: inout, char *rest
 * Returns: int. */
static int cmd_recolor(char *rest) {
    char nest_s[32];
    unsigned fr, fg, fb, tr, tg, tb;
    uint8_t nest;

    if (sscanf(rest, "%31s", nest_s) != 1) {
        fprintf(stderr, "ERR recolor usage\n");
        return -1;
    }
    if (strcmp(nest_s, "OFF") == 0) {
        if (ta_glass_set_title_recolor(TA_GLASS_TITLE_RC_OFF, 0, 0, 0, 0, 0,
                                       0) != 0) {
            fprintf(stderr, "ERR recolor OFF\n");
            return -1;
        }
        fprintf(stderr, "OK recolor OFF\n");
        return 0;
    }
    if (sscanf(rest, "%31s %u %u %u %u %u %u", nest_s, &fr, &fg, &fb, &tr, &tg,
               &tb) != 7) {
        fprintf(stderr, "ERR recolor usage\n");
        return -1;
    }
    if (strcmp(nest_s, "OUTSIDE") == 0) {
        nest = TA_GLASS_TITLE_RC_OUTSIDE;
    } else if (strcmp(nest_s, "INSIDE") == 0) {
        nest = TA_GLASS_TITLE_RC_INSIDE;
    } else {
        fprintf(stderr, "ERR recolor nest %s\n", nest_s);
        return -1;
    }
    if (ta_glass_set_title_recolor(nest, (uint8_t)fr, (uint8_t)fg, (uint8_t)fb,
                                   (uint8_t)tr, (uint8_t)tg, (uint8_t)tb) !=
        0) {
        fprintf(stderr, "ERR recolor set\n");
        return -1;
    }
    fprintf(stderr, "OK recolor %s\n", nest_s);
    return 0;
}

/* cmd_snap -- Cmd snap.
 * Arguments:
 *   rest: inout, char *rest
 * Returns: int. */
static int cmd_snap(char *rest) {
    char abs[PATH_MAX_G];
    char dir[PATH_MAX_G];
    char *slash;

    trim_inplace(rest);
    if (rest[0] == '\0') {
        fprintf(stderr, "ERR snap usage\n");
        return -1;
    }
    if (resolve_snap_path(rest, abs, sizeof(abs)) != 0) {
        fprintf(stderr, "ERR snap path\n");
        return -1;
    }
    snprintf(dir, sizeof(dir), "%s", abs);
    slash = strrchr(dir, '/');
    if (slash != NULL) {
        *slash = '\0';
        if (dir[0] != '\0' && mkdir_p(dir) != 0) {
            fprintf(stderr, "ERR snap mkdir %s\n", dir);
            return -1;
        }
    }
    if (ta_pack66_write_png_scaled(abs, PANEL, PANEL, g_fb, g_png_scale) != 0) {
        fprintf(stderr, "ERR snap write %s\n", abs);
        return -1;
    }
    printf("%s\n", abs);
    fflush(stdout);
    fprintf(stderr, "OK snap\n");
    return 0;
}

/* handle_line -- Handle line.
 * Arguments:
 *   line: inout, char *line
 * Returns: int. */
static int handle_line(char *line) {
    char *cmd;
    char *rest;

    trim_inplace(line);
    if (line[0] == '\0' || line[0] == '#') {
        return 0;
    }
    cmd = line;
    rest = line;
    while (*rest != '\0' && *rest != ' ' && *rest != '\t') {
        rest++;
    }
    if (*rest != '\0') {
        *rest = '\0';
        rest++;
        while (*rest == ' ' || *rest == '\t') {
            rest++;
        }
    }

    if (strcmp(cmd, "quit") == 0 || strcmp(cmd, "exit") == 0) {
        fprintf(stderr, "OK quit\n");
        return 1;
    }
    if (strcmp(cmd, "set") == 0) {
        return cmd_set(rest) == 0 ? 0 : -1;
    }
    if (strcmp(cmd, "status") == 0) {
        return cmd_status(rest) == 0 ? 0 : -1;
    }
    if (strcmp(cmd, "recolor") == 0) {
        return cmd_recolor(rest) == 0 ? 0 : -1;
    }
    if (strcmp(cmd, "clear") == 0) {
        memset(g_fb, 0, sizeof(g_fb));
        fprintf(stderr, "OK clear\n");
        return 0;
    }
    if (strcmp(cmd, "paint") == 0) {
        int n = ta_glass_paint();

        if (n < 0) {
            fprintf(stderr, "ERR paint\n");
            return -1;
        }
        fprintf(stderr, "OK paint %d\n", n);
        return 0;
    }
    if (strcmp(cmd, "clock") == 0) {
        unsigned long long ms;

        if (sscanf(rest, "%llu", &ms) != 1) {
            fprintf(stderr, "ERR clock usage\n");
            return -1;
        }
        ta_glass_set_now_ms((uint64_t)ms);
        fprintf(stderr, "OK clock %llu\n", ms);
        return 0;
    }
    if (strcmp(cmd, "update") == 0) {
        if (ta_glass_update() != 0) {
            fprintf(stderr, "ERR update\n");
            return -1;
        }
        fprintf(stderr, "OK update title=%d clock=%d\n",
                ta_glass_last_did_title(), ta_glass_last_did_clock());
        return 0;
    }
    if (strcmp(cmd, "snap") == 0) {
        return cmd_snap(rest) == 0 ? 0 : -1;
    }
    if (strcmp(cmd, "probe-red") == 0) {
        fprintf(stderr, "RESULT strong=%d\n", band_has_strong_channel(0));
        return 0;
    }
    if (strcmp(cmd, "probe-blue") == 0) {
        fprintf(stderr, "RESULT strong=%d\n", band_has_strong_channel(1));
        return 0;
    }
    if (strcmp(cmd, "nest") == 0) {
        fprintf(stderr, "RESULT nest=%u\n",
                (unsigned)ta_glass_title_recolor_nest());
        return 0;
    }
    fprintf(stderr, "ERR unknown %s\n", cmd);
    return -1;
}

/* usage -- Usage.
 * Arguments:
 *   argv0: in, const char *argv0
 * Returns: nothing. */
static void usage(const char *argv0) {
    fprintf(stderr,
            "Usage: %s [--out DIR] [--fw DIR] [--scale N] [--artwork PATH]\n"
            "Host test_driver REPL: stdin commands, stdout PNG paths only.\n",
            argv0);
}

/* main -- Main.
 * Arguments:
 *   argc: in, int argc
 *   argv: inout, char **argv
 * Returns: int. */
int main(int argc, char **argv) {
    char line[LINE_MAX_G];
    int i;

    for (i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--out") == 0 && i + 1 < argc) {
            snprintf(g_out_dir, sizeof(g_out_dir), "%s", argv[++i]);
        } else if (strcmp(argv[i], "--fw") == 0 && i + 1 < argc) {
            snprintf(g_fw, sizeof(g_fw), "%s", argv[++i]);
        } else if (strcmp(argv[i], "--artwork") == 0 && i + 1 < argc) {
            snprintf(g_artwork, sizeof(g_artwork), "%s", argv[++i]);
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
            fprintf(stderr, "ERR unknown arg %s\n", argv[i]);
            usage(argv[0]);
            return 1;
        }
    }

    /* Line-buffer stderr/stdout so Python can read replies promptly. */
    setvbuf(stdout, NULL, _IOLBF, 0);
    setvbuf(stderr, NULL, _IOLBF, 0);

    if (boot() != 0) {
        return 1;
    }
    fprintf(stderr, "OK ready\n");

    while (fgets(line, (int)sizeof(line), stdin) != NULL) {
        int rc = handle_line(line);

        if (rc == 1) {
            ta_glyph_bin_fini(&g_gb);
            return 0;
        }
        if (rc < 0) {
            ta_glyph_bin_fini(&g_gb);
            return 1;
        }
    }
    ta_glyph_bin_fini(&g_gb);
    return 0;
}
