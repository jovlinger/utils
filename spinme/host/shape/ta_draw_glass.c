#include "ta_draw_glass.h"

#include "ta_chrome_icons.h"
#include "ta_draw_phase1.h"
#include "ta_draw_update.h"
#include "ta_hit_dispatch.h"
#include "ta_shape_l2r.h"
#include "ta_shape_recolor.h"
#include "ta_shape_swap.h"
#include "ta_shape_t2b.h"
#include "ta_runtime_cfg.h"
#include "ta_stack_compose.h"
#include "ta_viewport.h"
#include "ta_wire.h"
#include "ta_ws_ui.h"
#include "ta_ir_glass.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Text slots (icons cover transport + nav). */
enum {
    TS_ZONE = 0,
    TS_ARTIST = 1,
    TS_ALBUM = 2,
    TS_TITLE = 3, /* viewport child */
    TS_VOLUME = 4,
    TS_CLOCK = 5,
    TS_N = 6
};

static const unsigned k_ts_idx[TS_N] = {
    TA_GLASS_IDX_ZONE,      TA_GLASS_IDX_ARTIST, TA_GLASS_IDX_ALBUM,
    TA_GLASS_IDX_TITLE_L2R, TA_GLASS_IDX_VOLUME, TA_GLASS_IDX_CLOCK};

/* Follow slot dirtied when each text slot changes. Zone/artist/album share
 * the META T2B on the ZONE UILayout. */
static const unsigned k_ts_follow[TS_N] = {
    TA_FOLLOW_ZONE,   TA_FOLLOW_ZONE,   TA_FOLLOW_ZONE,
    TA_FOLLOW_TITLE,  TA_FOLLOW_VOLUME, TA_FOLLOW_CLOCK};

typedef struct text_slot {
    ta_shape_l2r_t l2r;
    uint32_t pack[TA_GLASS_PACK_WORDS];
    int8_t kern[TA_GLASS_TEXT_MAX + 1];
    ta_pack66_t *px;
    size_t px_cap;
    uint16_t cap_w;
    char text[TA_GLASS_TEXT_MAX + 1];
} text_slot_t;

typedef struct glass_state {
    const ta_glass_backend_t *be;
    ta_glass_cfg_t cfg;
    int have_cfg;
    int installed;
    int lit;
    unsigned idle_s;
    unsigned uptime_s;
    unsigned screen_blank_s; /* from KV screen_blank_s */
    unsigned scroll_step;    /* from KV title_scroll_step */
    unsigned scroll_ms;      /* from KV title_scroll_ms */
    uint64_t now_ms;         /* last clock input (backend or set_now_ms) */
    int last_did_title;
    int last_did_clock;
    ta_shape_bitmap_t base;
    ta_shape_viewport_t title_vp;
    ta_shape_recolor_t title_rc;
    ta_pack66_t *title_rc_px;
    size_t title_rc_px_cap;
    uint8_t title_rc_nest; /* TA_GLASS_TITLE_RC_* */
    ta_shape_swap_t swap;
    ta_shape_bitmap_t transport_icon;
    ta_shape_bitmap_t nav_icon;
    ta_shape_bitmap_t debug_icon;
    ta_pack66_t transport_px[TA_CHROME_ICON_PX * TA_CHROME_ICON_PX];
    ta_pack66_t nav_px[TA_CHROME_NAV_PX * TA_CHROME_NAV_PX];
    ta_pack66_t debug_px[TA_CHROME_NAV_PX * TA_CHROME_NAV_PX];
    int nav_down; /* 0 = up arrow, 1 = down arrow (selecting) */
    int transport_drawn_key; /* packs playing + ink; -1 unknown */
    int selecting_overlay;   /* 1 draw 100x100 chooser ring */
    ta_wire_ctx_t wire;
    text_slot_t ts[TS_N];
    ta_shape_t2b_t meta_t2b;
    uint32_t meta_pack[8];
    int8_t meta_kern[4];
    ta_pack66_t *meta_px;
    size_t meta_px_cap;
    ta_shape_bitmap_t empty_bm;
    ta_pack66_t empty_px;
    ta_follow_chrome_t chrome;
    ta_draw_scene_t scene;
    ta_draw_node_t nodes[TA_FOLLOW_N];
    uint8_t polled;
    uint8_t desired;
    uint8_t playing;        /* desired transport glyph */
    uint8_t playing_polled; /* player-confirmed; low a2 until it matches */
    ta_glass_stats_t st;
} glass_state_t;

static glass_state_t g;

/* mark_all_dirty -- Mark all dirty.
 * Arguments: none.
 * Returns: nothing. */
static void mark_all_dirty(void);
/* meta_t2b_sync -- Meta t2b sync.
 * Arguments: none.
 * Returns: int. */
static int meta_t2b_sync(void);
/* title_wire_graph -- Title wire graph.
 * Arguments: none.
 * Returns: int. */
static int title_wire_graph(void);

/* wire_nav_glyph -- Wire nav glyph.
 * Arguments:
 *   down: in, int down
 * Returns: nothing. */
static void wire_nav_glyph(int down) {
    ta_glass_set_nav_down(down);
}

/* wire_selecting -- Wire selecting.
 * Arguments:
 *   on: in, int on
 * Returns: nothing. */
static void wire_selecting(int on) {
    g.selecting_overlay = on ? 1 : 0;
    if (g.installed) {
        mark_all_dirty();
    }
}

/* ta_glass_reset -- Ta glass reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_glass_reset(void) {
    memset(&g, 0, sizeof(g));
    g.lit = 1;
    g.screen_blank_s = (unsigned)atoi(TA_KV_DEF_SCREEN_BLANK_S);
    g.scroll_step = (unsigned)atoi(TA_KV_DEF_SCROLL_STEP);
    g.scroll_ms = (unsigned)atoi(TA_KV_DEF_SCROLL_MS);
    g.polled = TA_GLASS_UNKNOWN;
    g.desired = TA_GLASS_UNKNOWN;
    g.playing = TA_GLASS_UNKNOWN;
    g.playing_polled = TA_GLASS_UNKNOWN;
    g.transport_drawn_key = -1;
    ta_wire_reset(&g.wire);
    ta_hit_set_wire(NULL);
}

/* ta_glass_set_backend -- Ta glass set backend.
 * Arguments:
 *   b: in, const ta_glass_backend_t *b
 * Returns: nothing. */
void ta_glass_set_backend(const ta_glass_backend_t *b) {
    g.be = b;
}

/* ta_glass_set_cfg -- Ta glass set cfg.
 * Arguments:
 *   c: in, const ta_glass_cfg_t *c
 * Returns: nothing. */
void ta_glass_set_cfg(const ta_glass_cfg_t *c) {
    if (c == NULL) {
        g.have_cfg = 0;
        return;
    }
    g.cfg = *c;
    g.have_cfg = 1;
}

/* ta_glass_stats -- Ta glass stats.
 * Arguments: none.
 * Returns: const ta_glass_stats_t *. */
const ta_glass_stats_t *ta_glass_stats(void) {
    return &g.st;
}

/* ta_glass_installed -- Ta glass installed.
 * Arguments: none.
 * Returns: int. */
int ta_glass_installed(void) {
    return g.installed;
}

/* ta_glass_base_pixels -- Ta glass base pixels.
 * Arguments: none.
 * Returns: const ta_pack66_t *. */
const ta_pack66_t *ta_glass_base_pixels(void) {
    if (!g.have_cfg) {
        return NULL;
    }
    return g.cfg.base_pixels;
}

/* ta_glass_panel_size -- Ta glass panel size.
 * Arguments:
 *   out_w: out, uint16_t *out_w
 *   out_h: out, uint16_t *out_h
 * Returns: nothing. */
void ta_glass_panel_size(uint16_t *out_w, uint16_t *out_h) {
    if (out_w != NULL) {
        *out_w = g.have_cfg ? g.cfg.panel_w : 0;
    }
    if (out_h != NULL) {
        *out_h = g.have_cfg ? g.cfg.panel_h : 0;
    }
}

/* ta_glass_backlight -- Ta glass backlight.
 * Arguments: none.
 * Returns: int. */
int ta_glass_backlight(void) {
    return g.lit;
}

/* ta_glass_polled -- Ta glass polled.
 * Arguments: none.
 * Returns: int. */
int ta_glass_polled(void) {
    return g.polled == TA_GLASS_UNKNOWN ? -1 : (int)g.polled;
}

/* ta_glass_desired -- Ta glass desired.
 * Arguments: none.
 * Returns: int. */
int ta_glass_desired(void) {
    return g.desired == TA_GLASS_UNKNOWN ? -1 : (int)g.desired;
}

/* ta_glass_playing -- Ta glass playing.
 * Arguments: none.
 * Returns: int. */
int ta_glass_playing(void) {
    return g.playing == TA_GLASS_UNKNOWN ? -1 : (int)g.playing;
}

/* ta_glass_chrome -- Ta glass chrome.
 * Arguments: none.
 * Returns: const ta_follow_chrome_t *. */
const ta_follow_chrome_t *ta_glass_chrome(void) {
    return &g.chrome;
}

/* ta_glass_text -- Ta glass text.
 * Arguments:
 *   field: in, uint8_t field
 * Returns: const char *. */
const char *ta_glass_text(uint8_t field) {
    switch (field) {
    case TA_DRAW_TEXT_ZONE:
        return g.ts[TS_ZONE].text;
    case TA_DRAW_TEXT_ARTIST:
        return g.ts[TS_ARTIST].text;
    case TA_DRAW_TEXT_ALBUM:
        return g.ts[TS_ALBUM].text;
    case TA_DRAW_TEXT_TITLE:
        return g.ts[TS_TITLE].text;
    default:
        return "";
    }
}

/* ---- dirty bookkeeping -------------------------------------------------
 * Arguments:
 *   follow_slot: in, unsigned follow_slot
 * Returns: nothing. */

static void mark_follow_dirty(unsigned follow_slot) {
    ta_shape_bitmap_t *hdr;

    if (follow_slot >= g.chrome.n) {
        return;
    }
    hdr = ta_shape_table_get(ta_uilo_shape(g.chrome.uilo[follow_slot]));
    if (hdr != NULL) {
        hdr->dirty = 1;
    }
    g.chrome.uilo[follow_slot] = ta_uilo_set_dirty(g.chrome.uilo[follow_slot], 1);
}

/* mark_all_dirty -- Mark all dirty.
 * Arguments: none.
 * Returns: nothing. */
static void mark_all_dirty(void) {
    size_t i;

    for (i = 0; i < g.chrome.n; i++) {
        mark_follow_dirty((unsigned)i);
    }
    g.ts[TS_TITLE].l2r.dirty = 1;
    g.meta_t2b.dirty = 1;
}

/* Pack zone/artist/album L2Rs into the meta T2B; size h from children, w =
 * panel when radius is on so circle-edge ox fits in the exterior.
 * Arguments: none.
 * Returns: int. */
static int meta_t2b_sync(void) {
    unsigned idxs[3];
    size_t nw = 0;
    uint16_t need_h;
    uint16_t want_w;

    idxs[0] = TA_GLASS_IDX_ZONE;
    idxs[1] = TA_GLASS_IDX_ARTIST;
    idxs[2] = TA_GLASS_IDX_ALBUM;
    g.meta_kern[0] = (int8_t)g.cfg.gap;
    g.meta_kern[1] = (int8_t)g.cfg.gap;
    g.meta_kern[2] = 0;
    if (ta_shapepack_encode(g.meta_pack, 8, &nw, idxs, 3, TA_PACK_TAG_3x10) !=
        0) {
        return -1;
    }
    g.meta_t2b.tag = TA_SHAPE_TAG_T2B;
    g.meta_t2b.pack = g.meta_pack;
    g.meta_t2b.kernings = g.meta_kern;
    g.meta_t2b.n_items = 3;
    g.meta_t2b.justify = TA_T2B_JUSTIFY_LEFT;
    g.meta_t2b.radius = 0;
    g.meta_t2b.circle_cx = 0;
    g.meta_t2b.circle_cy = 0;
    if (g.cfg.panel_w > 0 && g.cfg.panel_h > 0) {
        uint16_t r = g.cfg.panel_w < g.cfg.panel_h ? g.cfg.panel_w / 2
                                                   : g.cfg.panel_h / 2;

        g.meta_t2b.radius = r;
        g.meta_t2b.circle_cx = (int16_t)(g.cfg.panel_w / 2);
        g.meta_t2b.circle_cy = (int16_t)(g.cfg.panel_h / 2);
    }
    if (ta_shape_t2b_compute_size(&g.meta_t2b) != 0) {
        return -1;
    }
    want_w = g.meta_t2b.radius > 0 ? g.cfg.panel_w : g.meta_t2b.w;
    if (want_w == 0) {
        want_w = 1;
    }
    g.meta_t2b.w = want_w;
    need_h = g.meta_t2b.h == 0 ? 1 : g.meta_t2b.h;
    if (g.meta_px == NULL || g.meta_px_cap < (size_t)want_w * (size_t)need_h) {
        size_t cap = (size_t)want_w * (size_t)need_h;

        if (g.be == NULL || g.be->alloc_px == NULL) {
            return -1;
        }
        g.meta_px = g.be->alloc_px(cap);
        if (g.meta_px == NULL) {
            return -1;
        }
        g.meta_px_cap = cap;
    }
    g.meta_t2b.pixels = g.meta_px;
    g.meta_t2b.h = need_h;
    g.meta_t2b.dirty = 1;
    return ta_shape_table_set(TA_GLASS_IDX_META_T2B,
                              (ta_shape_bitmap_t *)(void *)&g.meta_t2b);
}

/* ta_glass_base_dirty -- Ta glass base dirty.
 * Arguments: none.
 * Returns: nothing. */
void ta_glass_base_dirty(void) {
    if (!g.installed) {
        return;
    }
    /* Naive z+ policy (PLAN): a dirty base dirties everything above it. */
    mark_all_dirty();
}

/* ---- text construction -------------------------------------------------
 * Arguments:
 *   ch: in, char ch
 * Returns: int. */

static int glyph_ok(char ch) {
    if (g.cfg.glyphs == NULL || ch < 32 || ch > 126) {
        return 0;
    }
    return g.cfg.glyphs->idx[(unsigned)(ch - 32)] != 0;
}

/* Keep pixels; install an empty definition of width 1.
 * Arguments:
 *   s: inout, text_slot_t *s
 * Returns: nothing. */
static void set_empty_def(text_slot_t *s) {
    ta_pack66_t *px = s->l2r.pixels;

    s->pack[0] = 0;
    s->l2r.tag = TA_SHAPE_TAG_L2R;
    s->l2r.pack = s->pack;
    s->l2r.kernings = s->kern;
    s->l2r.n_items = 0;
    s->l2r.w = 1;
    s->l2r.h = g.cfg.text_h;
    s->l2r.pixels = px;
    s->l2r.dirty = 1;
}

/* Sanitize + clip ascii into the slot's L2R; pixels pointer preserved.
 * Arguments:
 *   s: inout, text_slot_t *s
 *   ascii: in, const char *ascii
 * Returns: int. */
static int build_text(text_slot_t *s, const char *ascii) {
    char buf[TA_GLASS_TEXT_MAX + 1];
    size_t n = 0;
    size_t i;
    ta_pack66_t *px = s->l2r.pixels;

    for (i = 0; ascii != NULL && ascii[i] != '\0' && n < TA_GLASS_TEXT_MAX;
         i++) {
        char ch = ascii[i];

        if (glyph_ok(ch)) {
            buf[n++] = ch;
        } else if (glyph_ok('?')) {
            buf[n++] = '?';
        }
    }
    buf[n] = '\0';
    for (;;) {
        ta_shape_l2r_t tmp;

        if (n == 0) {
            set_empty_def(s);
            s->l2r.pixels = px;
            return 0;
        }
        if (ta_text_build(&tmp, buf, g.cfg.glyphs, g.cfg.kern_table, s->pack,
                          TA_GLASS_PACK_WORDS, s->kern,
                          TA_GLASS_TEXT_MAX + 1) == 0 &&
            tmp.w <= s->cap_w && tmp.h <= g.cfg.text_h &&
            (size_t)tmp.w * (size_t)tmp.h <= s->px_cap) {
            s->l2r = tmp;
            s->l2r.pixels = px;
            s->l2r.dirty = 1;
            return 0;
        }
        /* Too wide (or unbuildable): drop the last char and retry. */
        buf[--n] = '\0';
    }
}

/* slot_set_text -- Slot set text.
 * Arguments:
 *   ts: in, int ts
 *   ascii: in, const char *ascii
 * Returns: int. */
static int slot_set_text(int ts, const char *ascii) {
    text_slot_t *s = &g.ts[ts];
    size_t len;

    if (ascii == NULL) {
        ascii = "";
    }
    len = strlen(ascii);
    if (len > TA_GLASS_TEXT_MAX) {
        len = TA_GLASS_TEXT_MAX;
    }
    if (strncmp(s->text, ascii, len) == 0 && s->text[len] == '\0') {
        return 0; /* unchanged: no dirty churn */
    }
    memcpy(s->text, ascii, len);
    s->text[len] = '\0';
    if (!g.installed) {
        return 0;
    }
    if (build_text(s, s->text) != 0) {
        g.st.errors++;
        return -1;
    }
    if (ts == TS_TITLE) {
        g.title_vp.ox = 0;
        g.title_vp.oy = 0;
        g.title_vp.dirty = 1;
        g.title_rc.dirty = 1;
    }
    if (ts == TS_ZONE || ts == TS_ARTIST || ts == TS_ALBUM) {
        if (meta_t2b_sync() != 0) {
            g.st.errors++;
            return -1;
        }
    }
    mark_follow_dirty(k_ts_follow[ts]);
    return 0;
}

/* ta_glass_set_text -- Ta glass set text.
 * Arguments:
 *   field: in, uint8_t field
 *   ascii: in, const char *ascii
 * Returns: int. */
int ta_glass_set_text(uint8_t field, const char *ascii) {
    int rc;

    switch (field) {
    case TA_DRAW_TEXT_ZONE:
        rc = slot_set_text(TS_ZONE, ascii);
        break;
    case TA_DRAW_TEXT_ARTIST:
        rc = slot_set_text(TS_ARTIST, ascii);
        break;
    case TA_DRAW_TEXT_ALBUM:
        rc = slot_set_text(TS_ALBUM, ascii);
        break;
    case TA_DRAW_TEXT_TITLE:
        rc = slot_set_text(TS_TITLE, ascii);
        break;
    default:
        return -1;
    }
    if (rc == 0) {
        g.st.text_sets++;
    }
    return rc;
}

/* transport_ink_a2 -- Transport ink a2.
 * Arguments: none.
 * Returns: uint8_t. */
static uint8_t transport_ink_a2(void) {
    /* Same idea as volume desired-vs-polled: faint until the player agrees. */
    if (g.playing == TA_GLASS_UNKNOWN || g.playing_polled == TA_GLASS_UNKNOWN) {
        return TA_CHROME_A2_SETTLED;
    }
    if (g.playing != g.playing_polled) {
        return TA_CHROME_A2_PENDING;
    }
    return TA_CHROME_A2_SETTLED;
}

/* transport_draw_key -- Transport draw key.
 * Arguments: none.
 * Returns: int. */
static int transport_draw_key(void) {
    return ((int)g.playing & 0xff) | ((int)transport_ink_a2() << 8);
}

/* represent_transport_icon -- Represent transport icon.
 * Arguments:
 *   force: in, int force
 * Returns: nothing. */
static void represent_transport_icon(int force) {
    uint8_t ink;
    int key = transport_draw_key();

    if (!force && g.transport_drawn_key == key && g.installed) {
        return;
    }
    g.transport_drawn_key = key;
    ink = transport_ink_a2();
    if (g.playing == 1) {
        ta_chrome_icon_pause_outline(g.transport_px, TA_CHROME_ICON_PX, ink);
    } else {
        ta_chrome_icon_play_outline(g.transport_px, TA_CHROME_ICON_PX, ink);
    }
    /* Invalidate the entire transport shape (full w x h), not a sub-rect. */
    g.transport_icon.w = TA_CHROME_ICON_PX;
    g.transport_icon.h = TA_CHROME_ICON_PX;
    g.transport_icon.dirty = 1;
    if (g.installed) {
        mark_follow_dirty(TA_FOLLOW_TRANSPORT);
    }
}

/* represent_nav_icon -- Represent nav icon.
 * Arguments: none.
 * Returns: nothing. */
static void represent_nav_icon(void) {
    if (g.nav_down) {
        ta_chrome_icon_down_solid(g.nav_px, TA_CHROME_NAV_PX);
    } else {
        ta_chrome_icon_up_solid(g.nav_px, TA_CHROME_NAV_PX);
    }
    g.nav_icon.w = TA_CHROME_NAV_PX;
    g.nav_icon.h = TA_CHROME_NAV_PX;
    g.nav_icon.dirty = 1;
    mark_follow_dirty(TA_FOLLOW_NAV);
}

/* represent_status -- Represent status.
 * Arguments: none.
 * Returns: nothing. */
static void represent_status(void) {
    char vol[8];
    uint8_t shown = g.polled;

    if (g.desired != TA_GLASS_UNKNOWN && g.desired != g.polled) {
        shown = g.desired; /* pending knob value leads the glass */
    }
    if (shown == TA_GLASS_UNKNOWN) {
        strcpy(vol, "---");
    } else {
        snprintf(vol, sizeof(vol), "%u", (unsigned)shown);
    }
    (void)slot_set_text(TS_VOLUME, vol);
    represent_transport_icon(0);
}

/* ta_glass_set_status -- Ta glass set status.
 * Arguments:
 *   polled: in, uint8_t polled
 *   desired: in, uint8_t desired
 *   playing: in, uint8_t playing
 *   playing_polled: in, uint8_t playing_polled
 * Returns: nothing. */
void ta_glass_set_status(uint8_t polled, uint8_t desired, uint8_t playing,
                         uint8_t playing_polled) {
    if (polled != TA_GLASS_UNKNOWN) {
        g.polled = polled > 100 ? 100 : polled;
    }
    if (desired != TA_GLASS_UNKNOWN) {
        g.desired = desired > 100 ? 100 : desired;
    }
    if (playing != TA_GLASS_UNKNOWN) {
        g.playing = playing ? 1 : 0;
    }
    if (playing_polled != TA_GLASS_UNKNOWN) {
        g.playing_polled = playing_polled ? 1 : 0;
    }
    g.st.status_sets++;
    represent_status();
}

/* ---- install -----------------------------------------------------------
 * Arguments:
 *   s: inout, text_slot_t *s
 *   cap_w: in, uint16_t cap_w
 * Returns: int. */

static int alloc_slot(text_slot_t *s, uint16_t cap_w) {
    s->cap_w = cap_w;
    s->px_cap = (size_t)cap_w * (size_t)g.cfg.text_h;
    if (s->px == NULL) {
        s->px = g.be->alloc_px(s->px_cap);
    }
    if (s->px == NULL) {
        return -1;
    }
    memset(s->px, 0, s->px_cap * sizeof(ta_pack66_t));
    s->l2r.pixels = s->px;
    return 0;
}

/* ta_glass_install_stack -- Ta glass install stack.
 * Arguments: none.
 * Returns: int. */
int ta_glass_install_stack(void) {
    unsigned shape_idx[TA_FOLLOW_N];
    ta_follow_metrics_t m;
    size_t i;

    if (g.be == NULL || g.be->alloc_px == NULL || g.be->push_rect == NULL ||
        !g.have_cfg || g.cfg.glyphs == NULL || g.cfg.text_h == 0 ||
        g.cfg.view_w == 0) {
        g.st.errors++;
        return -1;
    }
    {
        ta_runtime_cfg_t rc;

        (void)ta_runtime_cfg_load(&rc);
        g.screen_blank_s = rc.screen_blank_s;
        g.scroll_step = rc.scroll_step;
        g.scroll_ms = rc.scroll_ms;
    }
    /* Shapes into the table (glyph bitmaps are the glue's entries). */
    memset(&g.base, 0, sizeof(g.base));
    g.base.tag = TA_SHAPE_TAG_BITMAP;
    g.base.w = g.cfg.panel_w;
    g.base.h = g.cfg.panel_h;
    g.base.pixels = g.cfg.base_pixels;
    g.base.dirty = 1;
    if (ta_shape_table_set(TA_GLASS_IDX_BASE, &g.base) != 0) {
        return -1;
    }
    /* SwapShape root: child 0 is the follow page (base stand-in size; the
     * multi-layer chrome still paints when page==0). Later pages are
     * full-panel children added via ta_glass_add_page. */
    memset(&g.swap, 0, sizeof(g.swap));
    g.swap.tag = TA_SHAPE_TAG_SWAP;
    g.swap.dirty = 1;
    g.swap.n = 1;
    g.swap.active = 0;
    g.swap.child_idx[0] = TA_GLASS_IDX_BASE;
    if (ta_shape_swap_bind(&g.swap) != 0) {
        return -1;
    }
    if (ta_shape_table_set(TA_GLASS_IDX_SWAP,
                           (ta_shape_bitmap_t *)(void *)&g.swap) != 0) {
        return -1;
    }
    for (i = 0; i < TS_N; i++) {
        uint16_t cap_w = i == TS_TITLE ? (uint16_t)TA_GLASS_LINE_W_MAX
                                       : g.cfg.view_w;
        if (alloc_slot(&g.ts[i], cap_w) != 0) {
            g.st.errors++;
            return -1;
        }
        set_empty_def(&g.ts[i]);
        if (ta_shape_table_set(k_ts_idx[i],
                               (ta_shape_bitmap_t *)(void *)&g.ts[i].l2r) != 0) {
            return -1;
        }
    }
    memset(&g.title_vp, 0, sizeof(g.title_vp));
    g.title_vp.tag = TA_SHAPE_TAG_VIEWPORT;
    g.title_vp.w = g.cfg.view_w;
    g.title_vp.h = g.cfg.text_h;
    g.title_vp.child_idx = TA_GLASS_IDX_TITLE_L2R;
    g.title_vp.pixels = g.be->alloc_px((size_t)g.cfg.view_w * g.cfg.text_h);
    if (g.title_vp.pixels == NULL) {
        g.st.errors++;
        return -1;
    }
    g.title_vp.dirty = 1;
    if (ta_shape_table_set(TA_GLASS_IDX_TITLE_VP,
                           (ta_shape_bitmap_t *)(void *)&g.title_vp) != 0) {
        return -1;
    }
    /* Recolor pixmap sized for inside nest (full title L2R) or outside (vp). */
    {
        size_t rc_cap = (size_t)TA_GLASS_LINE_W_MAX * (size_t)g.cfg.text_h;

        g.title_rc_px = g.be->alloc_px(rc_cap);
        if (g.title_rc_px == NULL) {
            g.st.errors++;
            return -1;
        }
        g.title_rc_px_cap = rc_cap;
    }
    memset(&g.title_rc, 0, sizeof(g.title_rc));
    g.title_rc.tag = TA_SHAPE_TAG_RECOLOR;
    g.title_rc.pixels = g.title_rc_px;
    g.title_rc_nest = TA_GLASS_TITLE_RC_OFF;
    if (ta_shape_table_set(TA_GLASS_IDX_TITLE_RC,
                           (ta_shape_bitmap_t *)(void *)&g.title_rc) != 0) {
        return -1;
    }
    if (title_wire_graph() != 0) {
        return -1;
    }

    memset(&g.transport_icon, 0, sizeof(g.transport_icon));
    g.transport_icon.tag = TA_SHAPE_TAG_BITMAP;
    g.transport_icon.w = TA_CHROME_ICON_PX;
    g.transport_icon.h = TA_CHROME_ICON_PX;
    g.transport_icon.pixels = g.transport_px;
    g.transport_icon.dirty = 1;
    memset(&g.nav_icon, 0, sizeof(g.nav_icon));
    g.nav_icon.tag = TA_SHAPE_TAG_BITMAP;
    g.nav_icon.w = TA_CHROME_NAV_PX;
    g.nav_icon.h = TA_CHROME_NAV_PX;
    g.nav_icon.pixels = g.nav_px;
    g.nav_icon.dirty = 1;
    memset(&g.debug_icon, 0, sizeof(g.debug_icon));
    g.debug_icon.tag = TA_SHAPE_TAG_BITMAP;
    g.debug_icon.w = TA_CHROME_NAV_PX;
    g.debug_icon.h = TA_CHROME_NAV_PX;
    g.debug_icon.pixels = g.debug_px;
    g.debug_icon.dirty = 1;
    ta_chrome_icon_clear(g.debug_px, TA_CHROME_NAV_PX);
    ta_chrome_icon_down_solid(g.debug_px, TA_CHROME_NAV_PX);
    if (ta_shape_table_set(TA_GLASS_IDX_TRANSPORT, &g.transport_icon) != 0 ||
        ta_shape_table_set(TA_GLASS_IDX_NAV, &g.nav_icon) != 0 ||
        ta_shape_table_set(TA_GLASS_IDX_DEBUG, &g.debug_icon) != 0) {
        return -1;
    }

    g.installed = 1;
    /* Definitions from current state (texts survive a re-install). */
    for (i = 0; i < TS_N; i++) {
        if (build_text(&g.ts[i], g.ts[i].text) != 0) {
            g.st.errors++;
            return -1;
        }
    }
    if (g.ts[TS_ZONE].text[0] == '\0') {
        (void)slot_set_text(TS_ZONE, "spinme");
    }
    if (g.ts[TS_CLOCK].text[0] == '\0') {
        (void)slot_set_text(TS_CLOCK, "00:00:00");
    }
    represent_status();
    represent_transport_icon(1);
    represent_nav_icon();

    memset(&g.empty_bm, 0, sizeof(g.empty_bm));
    g.empty_bm.tag = TA_SHAPE_TAG_BITMAP;
    g.empty_bm.w = 1;
    g.empty_bm.h = 1;
    g.empty_px = TA_PACK66_TRANSPARENT;
    g.empty_bm.pixels = &g.empty_px;
    g.empty_bm.dirty = 0;
    if (ta_shape_table_set(TA_GLASS_IDX_EMPTY, &g.empty_bm) != 0) {
        return -1;
    }
    if (meta_t2b_sync() != 0) {
        g.st.errors++;
        return -1;
    }

    /* UILayouts: ZONE carries META T2B; artist/album slots are empty holes. */
    shape_idx[TA_FOLLOW_BASE] = TA_GLASS_IDX_BASE;
    shape_idx[TA_FOLLOW_ZONE] = TA_GLASS_IDX_META_T2B;
    shape_idx[TA_FOLLOW_ARTIST] = TA_GLASS_IDX_EMPTY;
    shape_idx[TA_FOLLOW_ALBUM] = TA_GLASS_IDX_EMPTY;
    shape_idx[TA_FOLLOW_TITLE] = TA_GLASS_IDX_TITLE_VP;
    shape_idx[TA_FOLLOW_VOLUME] = TA_GLASS_IDX_VOLUME;
    shape_idx[TA_FOLLOW_TRANSPORT] = TA_GLASS_IDX_TRANSPORT;
    shape_idx[TA_FOLLOW_CLOCK] = TA_GLASS_IDX_CLOCK;
    shape_idx[TA_FOLLOW_NAV] = TA_GLASS_IDX_NAV;
    shape_idx[TA_FOLLOW_DEBUG] = TA_GLASS_IDX_DEBUG;
    if (ta_follow_chrome_build(&g.chrome, shape_idx) != 0) {
        return -1;
    }
    memset(&m, 0, sizeof(m));
    m.panel_w = g.cfg.panel_w;
    m.panel_h = g.cfg.panel_h;
    m.text_x = g.cfg.text_x;
    m.text_y = g.cfg.text_y;
    m.text_h = g.cfg.text_h;
    m.gap = g.cfg.gap;
    m.button_y = g.cfg.button_y;
    m.transport_w = TA_CHROME_ICON_PX;
    m.transport_h = TA_CHROME_ICON_PX;
    m.nav_w = TA_CHROME_NAV_PX;
    m.nav_h = TA_CHROME_NAV_PX;
    m.debug_w = TA_CHROME_NAV_PX;
    m.debug_h = TA_CHROME_NAV_PX;
    if (ta_follow_chrome_place(&g.chrome, &m) != 0) {
        return -1;
    }
    /* Meta T2B: full-panel width at text_y; circle-edge justify in bake. */
    g.chrome.uilo[TA_FOLLOW_ZONE] =
        ta_uilo_make(1, 0, g.cfg.text_y, TA_GLASS_IDX_META_T2B);
    g.chrome.uilo[TA_FOLLOW_ARTIST] =
        ta_uilo_make(0, 0, 0, TA_GLASS_IDX_EMPTY);
    g.chrome.uilo[TA_FOLLOW_ALBUM] = ta_uilo_make(0, 0, 0, TA_GLASS_IDX_EMPTY);
    /* Volume / clock: left edge on the same circle as the meta stack. */
    if (g.meta_t2b.radius > 0) {
        int vol_y = ta_uilo_y(g.chrome.uilo[TA_FOLLOW_VOLUME]);
        int clk_y = ta_uilo_y(g.chrome.uilo[TA_FOLLOW_CLOCK]);
        int vox;
        int cox;
        ta_shape_t2b_t edge;

        edge = g.meta_t2b;
        edge.w = g.cfg.panel_w;
        edge.justify = TA_T2B_JUSTIFY_LEFT;
        vox = ta_t2b_child_ox(&edge, 0, vol_y, (int)g.ts[TS_VOLUME].l2r.w);
        cox = ta_t2b_child_ox(&edge, 0, clk_y, (int)g.ts[TS_CLOCK].l2r.w);
        g.chrome.uilo[TA_FOLLOW_VOLUME] = ta_uilo_make(
            1, vox, vol_y, TA_GLASS_IDX_VOLUME);
        g.chrome.uilo[TA_FOLLOW_CLOCK] =
            ta_uilo_make(1, cox, clk_y, TA_GLASS_IDX_CLOCK);
    }

    /* Scene: one node per slot; clock is represent-time. */
    memset(&g.scene, 0, sizeof(g.scene));
    memset(g.nodes, 0, sizeof(g.nodes));
    for (i = 0; i < TA_FOLLOW_N; i++) {
        g.nodes[i].shape_idx = shape_idx[i];
        g.nodes[i].update_enum = (uint8_t)TA_WS_UPD_NOOP;
    }
    /* App timed-update enums (ta_ws_ui): clock pack + title viewport scroll. */
    g.nodes[TA_FOLLOW_CLOCK].update_enum = (uint8_t)TA_WS_UPD_REPRESENT_TIME;
    g.nodes[TA_FOLLOW_TITLE].update_enum = (uint8_t)TA_WS_UPD_TITLE_SCROLL;
    g.scene.uilo = g.chrome.uilo;
    g.scene.accept_hit = g.chrome.accept_hit;
    g.scene.n_uilo = g.chrome.n;
    g.scene.nodes = g.nodes;
    g.scene.n_nodes = TA_FOLLOW_N;
    for (i = 0; i < 10; i++) {
        g.scene.digit_glyph[i] = g.cfg.glyphs->idx[(unsigned)('0' - 32) + i];
    }
    g.scene.colon_glyph = g.cfg.glyphs->idx[(unsigned)(':' - 32)];
    memcpy(g.scene.clock_hhmmss, g.ts[TS_CLOCK].text, 9);
    g.scene.clock_hhmmss[8] = '\0';

    g.wire.swap = &g.swap;
    g.wire.on_nav_glyph = wire_nav_glyph;
    g.wire.on_selecting = wire_selecting;
    ta_wire_reset(&g.wire);
    ta_hit_set_wire(&g.wire);

    mark_all_dirty();
    /* Empty follow holes must not push a 1x1 wipe at the origin. */
    g.chrome.uilo[TA_FOLLOW_ARTIST] =
        ta_uilo_make(0, -8, -8, TA_GLASS_IDX_EMPTY);
    g.chrome.uilo[TA_FOLLOW_ALBUM] =
        ta_uilo_make(0, -8, -8, TA_GLASS_IDX_EMPTY);
    g.st.installs++;
    return 0;
}

/* ---- update / paint ----------------------------------------------------
 * Arguments:
 *   on: in, int on
 * Returns: nothing. */

static void backlight(int on) {
    if (g.lit == on) {
        return;
    }
    g.lit = on;
    if (g.be != NULL && g.be->set_backlight != NULL) {
        g.be->set_backlight(on);
    }
    if (on) {
        g.st.wakes++;
    } else {
        g.st.sleeps++;
    }
}

/* read_now_ms -- Read now ms.
 * Arguments: none.
 * Returns: uint64_t. */
static uint64_t read_now_ms(void) {
    if (g.be != NULL && g.be->now_ms != NULL) {
        g.now_ms = g.be->now_ms();
    }
    return g.now_ms;
}

/* clock_string -- Clock string.
 * Arguments:
 *   out: out, char out[9]
 *   ms: in, uint64_t ms
 * Returns: nothing. */
static void clock_string(char out[9], uint64_t ms) {
    unsigned s;

    if (g.be != NULL && g.be->clock_hhmmss != NULL &&
        g.be->clock_hhmmss(out) == 0) {
        out[8] = '\0';
        return;
    }
    /* Prefer injected / wall millis; else cadence uptime. */
    if (ms != 0u) {
        s = (unsigned)((ms / 1000u) % 86400u);
    } else {
        s = g.uptime_s;
    }
    snprintf(out, 9, "%02u:%02u:%02u", (s / 3600u) % 100u, (s / 60u) % 60u,
             s % 60u);
}

/* ta_glass_set_now_ms -- Ta glass set now ms.
 * Arguments:
 *   ms: in, uint64_t ms
 * Returns: nothing. */
void ta_glass_set_now_ms(uint64_t ms) {
    g.now_ms = ms;
}

/* ta_glass_now_ms -- Ta glass now ms.
 * Arguments: none.
 * Returns: uint64_t. */
uint64_t ta_glass_now_ms(void) {
    return g.now_ms;
}

/* ta_glass_last_did_title -- Ta glass last did title.
 * Arguments: none.
 * Returns: int. */
int ta_glass_last_did_title(void) {
    return g.last_did_title;
}

/* ta_glass_last_did_clock -- Ta glass last did clock.
 * Arguments: none.
 * Returns: int. */
int ta_glass_last_did_clock(void) {
    return g.last_did_clock;
}

/* ta_glass_update -- Ta glass update.
 * Arguments: none.
 * Returns: int. */
int ta_glass_update(void) {
    char hhmmss[9];
    ta_ws_update_ctx_t ws;
    static char s_clock_prev[9];
    uint64_t ms;

    g.uptime_s++;
    if (g.lit) {
        g.idle_s++;
        if (g.idle_s >= g.screen_blank_s) {
            backlight(0);
        }
    }
    if (!g.installed) {
        return 0;
    }
    ms = read_now_ms();
    clock_string(hhmmss, ms);
    memcpy(g.scene.clock_hhmmss, hhmmss, 9);

    /* Application timed-update: switch(update_enum) -- not library code. */
    memset(&ws, 0, sizeof(ws));
    ws.now_ms = ms;
    memcpy(ws.clock_prev, s_clock_prev, 9);
    ws.clock_text_mirror = g.ts[TS_CLOCK].text;
    ws.title_vp = &g.title_vp;
    ws.title_content_w = g.ts[TS_TITLE].l2r.w;
    ws.title_view_w = g.title_vp.w;
    ws.scroll_ms = g.scroll_ms;
    ws.scroll_step_px = g.scroll_step;
    if (ta_draw_update(&g.scene, ta_ws_update_node, &ws) != 0) {
        g.st.errors++;
        return -1;
    }
    memcpy(s_clock_prev, ws.clock_prev, 9);
    g.last_did_clock = ws.did_clock;
    g.last_did_title = ws.did_title;
    if (ws.did_title) {
        g.st.scrolls++;
    }
    return 0;
}

/* ta_glass_page -- Ta glass page.
 * Arguments: none.
 * Returns: unsigned. */
unsigned ta_glass_page(void) {
    return g.swap.active;
}

/* ta_glass_set_page -- Ta glass set page.
 * Arguments:
 *   page: in, unsigned page
 * Returns: int. */
int ta_glass_set_page(unsigned page) {
    if (!g.installed) {
        return -1;
    }
    if (page == g.swap.active) {
        return 0;
    }
    if (ta_shape_swap_set_active(&g.swap, page) != 0) {
        return -1;
    }
    mark_all_dirty();
    return 0;
}

/* ta_glass_set_nav_down -- Ta glass set nav down.
 * Arguments:
 *   down: in, int down
 * Returns: nothing. */
void ta_glass_set_nav_down(int down) {
    int want = down ? 1 : 0;

    if (!g.installed || g.nav_down == want) {
        return;
    }
    g.nav_down = want;
    represent_nav_icon();
}

/* ta_glass_nav_down -- Ta glass nav down.
 * Arguments: none.
 * Returns: int. */
int ta_glass_nav_down(void) {
    return g.nav_down;
}

/* ta_glass_selecting -- Ta glass selecting.
 * Arguments: none.
 * Returns: int. */
int ta_glass_selecting(void) {
    return g.wire.selecting;
}

/* ta_glass_add_page -- Ta glass add page.
 * Arguments:
 *   shape_idx: in, unsigned shape_idx
 * Returns: int. */
int ta_glass_add_page(unsigned shape_idx) {
    ta_shape_bitmap_t *ch;

    if (!g.installed || g.swap.n >= TA_SWAP_MAX) {
        return -1;
    }
    ch = ta_shape_table_get(shape_idx);
    if (ch == NULL || ch->pixels == NULL || ch->w != g.base.w ||
        ch->h != g.base.h) {
        return -1;
    }
    g.swap.child_idx[g.swap.n] = shape_idx;
    g.swap.n++;
    g.swap.dirty = 1;
    if (ta_shape_swap_bind(&g.swap) != 0) {
        g.swap.n--;
        return -1;
    }
    return (int)(g.swap.n - 1);
}

/*
 * Paint: bounding-rect push with already-composited pixels.
 * Update marks dirty; bake fills local bitmaps; paint does not use per-row
 * RLC (mark_full was a no-op band). Granular RLC remains in ta_shape_draw for
 * tests / todo:15ee6723 research -- not the follow glass path.

 * Arguments:
 *   ex: in, int ex
 *   ey: in, int ey
 *   ew: in, int ew
 *   eh: in, int eh
 *   px: in, const ta_pack66_t *px
 *   stride_px: in, int stride_px
 * Returns: int. */
static int glass_push_xy(int ex, int ey, int ew, int eh, const ta_pack66_t *px,
                         int stride_px) {
    if (px == NULL || ew <= 0 || eh <= 0) {
        return -1;
    }
    if (g.be == NULL || g.be->push_rect == NULL) {
        return -1;
    }
    g.be->push_rect(ex, ey, ew, eh, px, stride_px);
    return 0;
}

/* ta_glass_paint -- Ta glass paint.
 * Arguments: none.
 * Returns: int. */
int ta_glass_paint(void) {
    ta_phase1_opts_t opts;
    ta_phase2_push_t pushes[TA_FOLLOW_N * 2];
    int n;
    int i;

    if (!g.installed) {
        return 0;
    }
    if (!g.lit) {
        return 0; /* dark glass: keep dirty for the wake paint */
    }
    /* Linked IR: ContentShape 2a + XYShape 2b + clear. Stub screen does
     * not write the panel; phase1/phase2 still own product pixels.
     * Host DRAW_CORE and firmware ta_host both static-link the same units. */
    (void)ta_ir_glass_paint();
    /* Non-zero SwapShape page: one full-panel child, not follow chrome. */
    if (g.swap.active != 0) {
        const ta_shape_bitmap_t *hdr;

        if (ta_shape_swap_bind(&g.swap) != 0 || g.swap.pixels == NULL) {
            g.st.errors++;
            return -1;
        }
        hdr = ta_shape_table_get(ta_shape_swap_active_idx(&g.swap));
        if (hdr == NULL || hdr->pixels == NULL) {
            g.st.errors++;
            return -1;
        }
        if (glass_push_xy(0, 0, (int)g.swap.w, (int)g.swap.h, hdr->pixels,
                          (int)hdr->w) != 0) {
            g.st.errors++;
            return -1;
        }
        g.swap.dirty = 0;
        g.st.pushes++;
        g.st.paints++;
        return 1;
    }
    memset(&opts, 0, sizeof(opts));
    opts.base_shape_idx = TA_GLASS_IDX_BASE;
    opts.base_x = ta_uilo_x(g.chrome.uilo[TA_FOLLOW_BASE]);
    opts.base_y = ta_uilo_y(g.chrome.uilo[TA_FOLLOW_BASE]);
    /* TITLE overlaps META on the transport band; transparent title paper +
     * stack_compose keeps album/artist ink under soft title glyphs. */
    opts.viewport_no_base = 1;
    if (ta_draw_phase1(&g.scene, &opts) != 0) {
        g.st.errors++;
        return -1;
    }
    n = ta_draw_phase2(&g.scene, pushes, sizeof(pushes) / sizeof(pushes[0]));
    if (n < 0) {
        g.st.errors++;
        return -1;
    }
    /* phase2 lists nearest first; the glass wants farthest first so a
     * partially overlapping lower never overpaints a nearer rect. */
    for (i = n - 1; i >= 0; i--) {
        const ta_shape_bitmap_t *hdr = ta_shape_table_get(pushes[i].shape_idx);
        int ex;
        int ey;
        int ew;
        int eh;

        if (hdr == NULL || hdr->pixels == NULL) {
            continue;
        }
        ex = pushes[i].exterior.x;
        ey = pushes[i].exterior.y;
        ew = pushes[i].exterior.w;
        eh = pushes[i].exterior.h;
        /* Compose under soft/overlapping exteriors: base + every farther
         * follow layer + this shape. TITLE sits on the transport band and
         * overlaps META album/artist; a bare title push with base crop
         * wiped that listing. Same for TRANSPORT/NAV hollow chrome. */
        if ((pushes[i].shape_idx == TA_GLASS_IDX_TRANSPORT ||
             pushes[i].shape_idx == TA_GLASS_IDX_NAV ||
             pushes[i].shape_idx == TA_GLASS_IDX_TITLE_VP ||
             pushes[i].shape_idx == TA_GLASS_IDX_TITLE_RC) &&
            ew > 0 && eh > 0 &&
            (size_t)ew * (size_t)eh <=
                (size_t)g.cfg.panel_w * (size_t)g.cfg.panel_h) {
            ta_pack66_t *composed;
            size_t top_slot = TA_FOLLOW_TRANSPORT;
            size_t slot;

            composed = (ta_pack66_t *)malloc((size_t)ew * (size_t)eh *
                                             sizeof(ta_pack66_t));
            if (composed == NULL) {
                g.st.errors++;
                return -1;
            }
            for (slot = 0; slot < g.chrome.n; slot++) {
                if (ta_uilo_shape(g.chrome.uilo[slot]) == pushes[i].shape_idx) {
                    top_slot = slot;
                    break;
                }
            }
            if (ta_stack_compose_exterior(
                    composed, (uint16_t)ew, (uint16_t)eh, ex, ey, &g.base,
                    ta_uilo_x(g.chrome.uilo[TA_FOLLOW_BASE]),
                    ta_uilo_y(g.chrome.uilo[TA_FOLLOW_BASE]), g.chrome.uilo,
                    g.chrome.n, top_slot, hdr) == 0) {
                if (glass_push_xy(ex, ey, ew, eh, composed, ew) != 0) {
                    free(composed);
                    g.st.errors++;
                    return -1;
                }
                free(composed);
                g.st.pushes++;
                continue;
            }
            free(composed);
        }
        if (glass_push_xy(ex, ey, ew, eh, hdr->pixels, (int)hdr->w) != 0) {
            g.st.errors++;
            return -1;
        }
        g.st.pushes++;
    }
    if (g.selecting_overlay && g.cfg.panel_w >= 100 && g.cfg.panel_h >= 100) {
        ta_pack66_t *ring =
            (ta_pack66_t *)malloc(100u * 100u * sizeof(ta_pack66_t));
        int cx = 50;
        int cy = 50;
        int x;
        int y;
        ta_pack66_t accent = ta_pack66_rgba(50, 40, 8, 3);

        if (ring == NULL) {
            g.st.errors++;
            return -1;
        }
        ta_chrome_icon_clear(ring, 100);
        for (y = 0; y < 100; y++) {
            for (x = 0; x < 100; x++) {
                int dx = x - cx;
                int dy = y - cy;
                int d2 = dx * dx + dy * dy;

                if (d2 <= 50 * 50 && d2 >= 42 * 42) {
                    ring[(size_t)y * 100u + (size_t)x] = accent;
                }
            }
        }
        if (glass_push_xy((int)g.cfg.panel_w / 2 - 50,
                          (int)g.cfg.panel_h / 2 - 50, 100, 100, ring,
                          100) != 0) {
            free(ring);
            g.st.errors++;
            return -1;
        }
        free(ring);
        g.st.pushes++;
        n++;
    }
    g.st.paints++;
    return n;
}

/* ta_glass_scroll_ox -- Ta glass scroll ox.
 * Arguments:
 *   ox: in, int16_t ox
 * Returns: int. */
int ta_glass_scroll_ox(int16_t ox) {
    if (!g.installed) {
        return 0;
    }
    if (g.ts[TS_TITLE].l2r.w <= g.title_vp.w) {
        return 0; /* fits: no scroll churn */
    }
    g.title_vp.ox = ox;
    g.title_vp.dirty = 1;
    g.title_rc.dirty = 1;
    mark_follow_dirty(TA_FOLLOW_TITLE);
    g.st.scrolls++;
    return 1;
}

/*
 * Product TITLE graph:
 *   OFF:     follow TITLE -> VP -> L2R
 *   OUTSIDE: follow TITLE -> Recolor -> VP -> L2R
 *   INSIDE:  follow TITLE -> VP -> Recolor -> L2R

 * Arguments: none.
 * Returns: int. */
static int title_wire_graph(void) {
    unsigned title_root = TA_GLASS_IDX_TITLE_VP;

    if (g.title_rc_nest == TA_GLASS_TITLE_RC_OUTSIDE) {
        g.title_vp.child_idx = TA_GLASS_IDX_TITLE_L2R;
        g.title_rc.child_idx = TA_GLASS_IDX_TITLE_VP;
        title_root = TA_GLASS_IDX_TITLE_RC;
    } else if (g.title_rc_nest == TA_GLASS_TITLE_RC_INSIDE) {
        g.title_rc.child_idx = TA_GLASS_IDX_TITLE_L2R;
        g.title_vp.child_idx = TA_GLASS_IDX_TITLE_RC;
        title_root = TA_GLASS_IDX_TITLE_VP;
    } else {
        g.title_vp.child_idx = TA_GLASS_IDX_TITLE_L2R;
        g.title_rc.child_idx = TA_GLASS_IDX_TITLE_L2R;
        title_root = TA_GLASS_IDX_TITLE_VP;
    }
    g.title_vp.dirty = 1;
    g.title_rc.dirty = 1;
    g.ts[TS_TITLE].l2r.dirty = 1;
    if (ta_shape_table_set(TA_GLASS_IDX_TITLE_VP,
                           (ta_shape_bitmap_t *)(void *)&g.title_vp) != 0 ||
        ta_shape_table_set(TA_GLASS_IDX_TITLE_RC,
                           (ta_shape_bitmap_t *)(void *)&g.title_rc) != 0) {
        return -1;
    }
    if (g.installed) {
        g.chrome.uilo[TA_FOLLOW_TITLE] = ta_uilo_make(
            1, ta_uilo_x(g.chrome.uilo[TA_FOLLOW_TITLE]),
            ta_uilo_y(g.chrome.uilo[TA_FOLLOW_TITLE]), title_root);
        g.nodes[TA_FOLLOW_TITLE].shape_idx = title_root;
        mark_follow_dirty(TA_FOLLOW_TITLE);
    }
    return 0;
}

/* ta_glass_set_title_recolor -- Ta glass set title recolor.
 * Arguments:
 *   nest: in, uint8_t nest
 *   from_r6: in, uint8_t from_r6
 *   from_g6: in, uint8_t from_g6
 *   from_b6: in, uint8_t from_b6
 *   to_r6: in, uint8_t to_r6
 *   to_g6: in, uint8_t to_g6
 *   to_b6: in, uint8_t to_b6
 * Returns: int. */
int ta_glass_set_title_recolor(uint8_t nest, uint8_t from_r6, uint8_t from_g6,
                               uint8_t from_b6, uint8_t to_r6, uint8_t to_g6,
                               uint8_t to_b6) {
    if (!g.installed || g.title_rc_px == NULL) {
        return -1;
    }
    if (nest != TA_GLASS_TITLE_RC_OFF && nest != TA_GLASS_TITLE_RC_OUTSIDE &&
        nest != TA_GLASS_TITLE_RC_INSIDE) {
        return -1;
    }
    g.title_rc_nest = nest;
    g.title_rc.from_r6 = (uint8_t)(from_r6 & 63u);
    g.title_rc.from_g6 = (uint8_t)(from_g6 & 63u);
    g.title_rc.from_b6 = (uint8_t)(from_b6 & 63u);
    g.title_rc.to_r6 = (uint8_t)(to_r6 & 63u);
    g.title_rc.to_g6 = (uint8_t)(to_g6 & 63u);
    g.title_rc.to_b6 = (uint8_t)(to_b6 & 63u);
    return title_wire_graph();
}

/* ta_glass_title_recolor_nest -- Ta glass title recolor nest.
 * Arguments: none.
 * Returns: uint8_t. */
uint8_t ta_glass_title_recolor_nest(void) { return g.title_rc_nest; }

/* ta_glass_scroll_step -- Ta glass scroll step.
 * Arguments: none.
 * Returns: int. */
int ta_glass_scroll_step(void) {
    int before;

    if (!g.installed) {
        return 0;
    }
    /* Legacy empty SCROLL_OX: advance injected clock one scroll_ms tick when
     * there is no wall-clock backend, then recompute ox from time. */
    if (g.be == NULL || g.be->now_ms == NULL) {
        g.now_ms += (g.scroll_ms != 0u) ? (uint64_t)g.scroll_ms : 40u;
    }
    before = (int)g.title_vp.ox;
    if (ta_glass_update() != 0) {
        return 0;
    }
    return g.last_did_title && (int)g.title_vp.ox != before ? 1 : g.last_did_title;
}

/* ---- input -------------------------------------------------------------
 * Arguments:
 *   w: inout, uint16_t w[TA_FOLLOW_N]
 *   h: inout, uint16_t h[TA_FOLLOW_N]
 * Returns: nothing. */

void ta_glass_hit_boxes(uint16_t w[TA_FOLLOW_N], uint16_t h[TA_FOLLOW_N]) {
    size_t i;

    for (i = 0; i < TA_FOLLOW_N; i++) {
        const ta_shape_bitmap_t *hdr = NULL;

        if (i < g.chrome.n) {
            hdr = ta_shape_table_get(ta_uilo_shape(g.chrome.uilo[i]));
        }
        w[i] = hdr != NULL ? hdr->w : 0;
        h[i] = hdr != NULL ? hdr->h : 0;
        if (i == TA_FOLLOW_TRANSPORT || i == TA_FOLLOW_NAV ||
            i == TA_FOLLOW_DEBUG) {
            w[i] = (uint16_t)(w[i] + 2u * g.cfg.hit_pad_x);
            h[i] = (uint16_t)(h[i] + 2u * g.cfg.hit_pad_y);
        }
    }
}

/* Any input is activity; a dark glass lights first. Returns 1 if it woke.
 * Arguments: none.
 * Returns: int. */
static int activity(void) {
    g.idle_s = 0;
    if (!g.lit) {
        backlight(1);
        (void)ta_glass_paint();
        return 1;
    }
    return 0;
}

/* ta_glass_touch -- Ta glass touch.
 * Arguments:
 *   x: in, uint16_t x
 *   y: in, uint16_t y
 *   session: in, ta_session_id_t session
 * Returns: int. */
int ta_glass_touch(uint16_t x, uint16_t y, ta_session_id_t session) {
    uint16_t w[TA_FOLLOW_N];
    uint16_t h[TA_FOLLOW_N];
    int rc;

    if (activity()) {
        /* A dark tap lights the glass; it does not hit-test, so it cannot
         * toggle transport by accident. */
        return 1;
    }
    if (!g.installed) {
        g.st.misses++;
        return 1;
    }
    ta_glass_hit_boxes(w, h);
    rc = ta_react_touch(&g.chrome, x, y, session, w, h);
    if (rc == 0) {
        g.st.hits++;
    } else if (rc == 1) {
        g.st.misses++;
    } else {
        g.st.errors++;
    }
    return rc;
}

/* ta_glass_rotate -- Ta glass rotate.
 * Arguments:
 *   steps: in, int8_t steps
 *   session: in, ta_session_id_t session
 * Returns: int. */
int ta_glass_rotate(int8_t steps, ta_session_id_t session) {
    (void)activity();
    if (steps == 0) {
        return 1;
    }
    if (ta_react_rotate(steps, session) != 0) {
        g.st.errors++;
        return -1;
    }
    g.st.hits++;
    return 0;
}
