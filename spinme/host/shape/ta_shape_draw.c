#include "ta_shape_draw.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Heap table: 1024 slots is too large for ESP32 DRAM BSS. */
static ta_sd_shape_t *g_tab;

/* ensure_tab -- Ensure tab.
 * Arguments: none.
 * Returns: int. */
static int ensure_tab(void) {
    if (g_tab != NULL) {
        return 0;
    }
    g_tab = (ta_sd_shape_t *)calloc(TA_SD_SLOTS, sizeof(ta_sd_shape_t));
    return g_tab == NULL ? -1 : 0;
}

/* ta_sd_reset -- Ta sd reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_sd_reset(void) {
    unsigned i;

    if (g_tab == NULL) {
        (void)ensure_tab();
        return;
    }
    for (i = 0; i < TA_SD_SLOTS; i++) {
        free(g_tab[i].pixels);
        memset(&g_tab[i], 0, sizeof(g_tab[i]));
        g_tab[i].tag = TA_SD_TAG_NONE;
    }
}

/* ta_sd_get -- Ta sd get.
 * Arguments:
 *   idx: in, unsigned idx
 * Returns: ta_sd_shape_t *. */
ta_sd_shape_t *ta_sd_get(unsigned idx) {
    if (ensure_tab() != 0 || idx >= TA_SD_SLOTS) {
        return NULL;
    }
    return &g_tab[idx];
}

/* ta_sd_pack3 -- Ta sd pack3.
 * Arguments:
 *   a: in, unsigned a
 *   b: in, unsigned b
 *   c: in, unsigned c
 * Returns: uint32_t. */
uint32_t ta_sd_pack3(unsigned a, unsigned b, unsigned c) {
    return (3u << 30) | ((a & TA_SD_REF_MASK) << 20) |
           ((b & TA_SD_REF_MASK) << 10) | (c & TA_SD_REF_MASK);
}

/* ta_sd_unpack3 -- Ta sd unpack3.
 * Arguments:
 *   word: in, uint32_t word
 *   a: inout, unsigned *a
 *   b: inout, unsigned *b
 *   c: inout, unsigned *c
 * Returns: nothing. */
void ta_sd_unpack3(uint32_t word, unsigned *a, unsigned *b, unsigned *c) {
    if (a) {
        *a = (word >> 20) & TA_SD_REF_MASK;
    }
    if (b) {
        *b = (word >> 10) & TA_SD_REF_MASK;
    }
    if (c) {
        *c = word & TA_SD_REF_MASK;
    }
}

/* ta_sd_rlc_n -- Ta sd rlc n.
 * Arguments:
 *   s: in, const ta_sd_shape_t *s
 * Returns: unsigned. */
unsigned ta_sd_rlc_n(const ta_sd_shape_t *s) {
    unsigned n;

    if (s == NULL) {
        return TA_SD_RLC_N;
    }
    n = s->rlc_n ? (unsigned)s->rlc_n : (unsigned)TA_SD_RLC_N;
    if (n > TA_SD_RLC_N_MAX) {
        n = TA_SD_RLC_N_MAX;
    }
    if (n == 0) {
        n = TA_SD_RLC_N;
    }
    return n;
}

/* ta_sd_rlc_max_ranges -- Ta sd rlc max ranges.
 * Arguments:
 *   s: in, const ta_sd_shape_t *s
 * Returns: unsigned. */
unsigned ta_sd_rlc_max_ranges(const ta_sd_shape_t *s) {
    return ta_sd_rlc_n(s) * TA_SD_RLC_RANGES_PER_WORD;
}

/* px_words -- Px words.
 * Arguments:
 *   tag: in, uint8_t tag
 *   w: in, uint16_t w
 *   h: in, uint16_t h
 *   rlc_n: in, unsigned rlc_n
 * Returns: size_t. */
static size_t px_words(uint8_t tag, uint16_t w, uint16_t h, unsigned rlc_n) {
    size_t n = (size_t)w * (size_t)h;
    if (tag == TA_SD_TAG_XY) {
        n += (size_t)h * (size_t)rlc_n;
    }
    return n;
}

/* ta_sd_alloc_bitmap_rlc -- Ta sd alloc bitmap rlc.
 * Arguments:
 *   idx: in, unsigned idx
 *   tag: in, uint8_t tag
 *   w: in, uint16_t w
 *   h: in, uint16_t h
 *   rlc_n_words: in, uint8_t rlc_n_words
 * Returns: int. */
int ta_sd_alloc_bitmap_rlc(unsigned idx, uint8_t tag, uint16_t w, uint16_t h,
                           uint8_t rlc_n_words) {
    ta_sd_shape_t *s;
    size_t n;
    ta_pack66_t *px;
    unsigned rlc_n;

    if (ensure_tab() != 0 || idx == TA_SD_NONE || idx >= TA_SD_SLOTS ||
        w == 0 || h == 0) {
        return -1;
    }
    if (tag != TA_SD_TAG_BITMAP && tag != TA_SD_TAG_XY &&
        tag != TA_SD_TAG_COMPOSITE) {
        return -1;
    }
    rlc_n = rlc_n_words ? (unsigned)rlc_n_words : (unsigned)TA_SD_RLC_N;
    if (rlc_n > TA_SD_RLC_N_MAX) {
        return -1;
    }
    s = &g_tab[idx];
    n = px_words(tag, w, h, tag == TA_SD_TAG_XY ? rlc_n : 0u);
    px = (ta_pack66_t *)calloc(n, sizeof(ta_pack66_t));
    if (px == NULL) {
        return -1;
    }
    /* Keep badness across scratch XY realloc so multi-exterior paints accumulate. */
    {
        float ov_avg = s->badness_overflow_avg;
        float sl_avg = s->badness_slack_avg;
        uint32_t paints = s->badness_paints;

        free(s->pixels);
        memset(s, 0, sizeof(*s));
        s->tag = tag;
        s->w = w;
        s->h = h;
        s->pixels = px;
        s->dirty = 1;
        if (tag == TA_SD_TAG_XY) {
            s->rlc_n = (uint8_t)rlc_n;
            s->badness_overflow_avg = ov_avg;
            s->badness_slack_avg = sl_avg;
            s->badness_paints = paints;
        }
    }
    return 0;
}

/* ta_sd_alloc_bitmap -- Ta sd alloc bitmap.
 * Arguments:
 *   idx: in, unsigned idx
 *   tag: in, uint8_t tag
 *   w: in, uint16_t w
 *   h: in, uint16_t h
 * Returns: int. */
int ta_sd_alloc_bitmap(unsigned idx, uint8_t tag, uint16_t w, uint16_t h) {
    return ta_sd_alloc_bitmap_rlc(idx, tag, w, h, 0);
}

/* ta_sd_free -- Ta sd free.
 * Arguments:
 *   idx: in, unsigned idx
 * Returns: nothing. */
void ta_sd_free(unsigned idx) {
    ta_sd_shape_t *s;

    if (g_tab == NULL || idx == TA_SD_NONE || idx >= TA_SD_SLOTS) {
        return;
    }
    s = &g_tab[idx];
    free(s->pixels);
    memset(s, 0, sizeof(*s));
    s->tag = TA_SD_TAG_NONE;
}

/* ta_sd_rlc_clear_row -- Ta sd rlc clear row.
 * Arguments:
 *   row_words: inout, ta_sd_rlc_word_t *row_words
 *   n_words: in, unsigned n_words
 * Returns: nothing. */
void ta_sd_rlc_clear_row(ta_sd_rlc_word_t *row_words, unsigned n_words) {
    unsigned i;

    if (row_words == NULL || n_words == 0) {
        return;
    }
    if (n_words > TA_SD_RLC_N_MAX) {
        n_words = TA_SD_RLC_N_MAX;
    }
    for (i = 0; i < n_words; i++) {
        row_words[i] = 0;
    }
}

/* encode_pair -- Encode pair.
 * Arguments:
 *   bytes: inout, uint8_t *bytes
 *   off_u: in, uint8_t off_u
 *   len_u: in, uint8_t len_u
 * Returns: nothing. */
static void encode_pair(uint8_t *bytes, uint8_t off_u, uint8_t len_u) {
    bytes[0] = off_u;
    bytes[1] = len_u;
}

/* ta_sd_rlc_set_ranges -- Ta sd rlc set ranges.
 * Arguments:
 *   row_words: inout, ta_sd_rlc_word_t *row_words
 *   n_words: in, unsigned n_words
 *   off_u: in, const uint8_t *off_u
 *   len_u: in, const uint8_t *len_u
 *   n_in: in, int n_in
 * Returns: int. */
int ta_sd_rlc_set_ranges(ta_sd_rlc_word_t *row_words, unsigned n_words,
                         const uint8_t *off_u, const uint8_t *len_u, int n_in) {
    uint8_t bytes[TA_SD_RLC_N_MAX * 4];
    int i;
    unsigned max_r;

    if (row_words == NULL || n_words == 0 || n_words > TA_SD_RLC_N_MAX ||
        off_u == NULL || len_u == NULL || n_in < 0) {
        return -1;
    }
    max_r = n_words * TA_SD_RLC_RANGES_PER_WORD;
    if ((unsigned)n_in > max_r) {
        return -1;
    }
    memset(bytes, 0, sizeof(bytes));
    for (i = 0; i < n_in; i++) {
        encode_pair(bytes + (size_t)i * 2u, off_u[i], len_u[i]);
    }
    memcpy(row_words, bytes, (size_t)n_words * sizeof(ta_sd_rlc_word_t));
    return 0;
}

/* ta_sd_rlc_merge_to_n -- Ta sd rlc merge to n.
 * Arguments:
 *   off_u: inout, uint8_t *off_u
 *   len_u: inout, uint8_t *len_u
 *   n_in: in, int n_in
 *   max_out: in, int max_out
 * Returns: int. */
int ta_sd_rlc_merge_to_n(uint8_t *off_u, uint8_t *len_u, int n_in, int max_out) {
    int n = n_in;

    if (off_u == NULL || len_u == NULL || n_in < 0 || max_out < 1) {
        return -1;
    }
    /* Drop null lens; assume sorted by off. */
    {
        int w = 0;
        int i;
        for (i = 0; i < n; i++) {
            if (len_u[i] == 0) {
                continue;
            }
            off_u[w] = off_u[i];
            len_u[w] = len_u[i];
            w++;
        }
        n = w;
    }
    while (n > max_out) {
        int best = 0;
        int best_gap = 1000;
        int i;
        for (i = 0; i < n - 1; i++) {
            int end = (int)off_u[i] + (int)len_u[i];
            int gap = (int)off_u[i + 1] - end;
            if (gap < best_gap) {
                best_gap = gap;
                best = i;
            }
        }
        /* Merge best with best+1. */
        {
            int end0 = (int)off_u[best] + (int)len_u[best];
            int end1 = (int)off_u[best + 1] + (int)len_u[best + 1];
            int new_end = end1 > end0 ? end1 : end0;
            len_u[best] = (uint8_t)(new_end - (int)off_u[best]);
            {
                int j;
                for (j = best + 1; j < n - 1; j++) {
                    off_u[j] = off_u[j + 1];
                    len_u[j] = len_u[j + 1];
                }
            }
            n--;
        }
    }
    return n;
}

/* ta_sd_xy_rlc -- Ta sd xy rlc.
 * Arguments:
 *   xy: inout, ta_sd_shape_t *xy
 * Returns: ta_sd_rlc_word_t *. */
ta_sd_rlc_word_t *ta_sd_xy_rlc(ta_sd_shape_t *xy) {
    if (xy == NULL || xy->tag != TA_SD_TAG_XY || xy->pixels == NULL) {
        return NULL;
    }
    return (ta_sd_rlc_word_t *)(xy->pixels + (size_t)xy->w * (size_t)xy->h);
}

/* ta_sd_word -- Ta sd word.
 * Arguments:
 *   r6: in, uint8_t r6
 *   g6: in, uint8_t g6
 *   b6: in, uint8_t b6
 *   a2: in, uint8_t a2
 * Returns: ta_pack66_t. */
ta_pack66_t ta_sd_word(uint8_t r6, uint8_t g6, uint8_t b6, uint8_t a2) {
    return ((ta_pack66_t)(r6 & 0x3f)) | ((ta_pack66_t)(g6 & 0x3f) << 8) |
           ((ta_pack66_t)(b6 & 0x3f) << 16) |
           ((ta_pack66_t)(a2 & 3u) << TA_PACK66_A2_SHIFT);
}

/* raw_rgb -- Raw rgb.
 * Arguments:
 *   px: in, ta_pack66_t px
 *   r: inout, uint8_t *r
 *   g: inout, uint8_t *g
 *   b: inout, uint8_t *b
 * Returns: nothing. */
static void raw_rgb(ta_pack66_t px, uint8_t *r, uint8_t *g, uint8_t *b) {
    *r = (uint8_t)(px & 0x3fu);
    *g = (uint8_t)((px >> 8) & 0x3fu);
    *b = (uint8_t)((px >> 16) & 0x3fu);
}

/* clamp6 -- Clamp6.
 * Arguments:
 *   v: in, unsigned v
 * Returns: uint8_t. */
static uint8_t clamp6(unsigned v) {
    return (uint8_t)(v > 63u ? 63u : v);
}

/* ta_sd_blend -- Ta sd blend.
 * Arguments:
 *   dst: in, ta_pack66_t dst
 *   src: in, ta_pack66_t src
 * Returns: ta_pack66_t. */
ta_pack66_t ta_sd_blend(ta_pack66_t dst, ta_pack66_t src) {
    uint8_t sr, sg, sb, sa;
    uint8_t dr, dg, db, da;
    unsigned ws;
    unsigned wd;
    unsigned inv_s;
    unsigned out_w;
    unsigned num_r;
    unsigned num_g;
    unsigned num_b;

    /* Exactly one transparent pixel. */
    if (src == TA_PACK66_TRANSPARENT) {
        return dst;
    }
    sa = (uint8_t)((src >> TA_PACK66_A2_SHIFT) & 3u);
    /* Transparent paper keeps true src (incl. a2 1..3); no resolve vs black. */
    if (dst == TA_PACK66_TRANSPARENT) {
        return src;
    }
    da = (uint8_t)((dst >> TA_PACK66_A2_SHIFT) & 3u);
    raw_rgb(src, &sr, &sg, &sb);
    raw_rgb(dst, &dr, &dg, &db);
    /* a2==0 and RGB nonzero: clamped additive (glyphs never emit this). */
    if (sa == 0u) {
        return ta_sd_word(clamp6((unsigned)dr + (unsigned)sr),
                          clamp6((unsigned)dg + (unsigned)sg),
                          clamp6((unsigned)db + (unsigned)sb),
                          da >= 3u ? 3u : da);
    }
    ws = ta_pack66_a2_weight(sa);
    wd = ta_pack66_a2_weight(da);
    if (ws >= TA_PACK66_A2_WEIGHT_MAX) {
        return src;
    }
    /* a2 1..2: 25%/50% src-over (glyph AA); a2 3 already returned above. */
    inv_s = TA_PACK66_A2_WEIGHT_MAX - ws;
    out_w = ws + (wd * inv_s) / TA_PACK66_A2_WEIGHT_MAX;
    if (out_w == 0u) {
        return TA_PACK66_TRANSPARENT;
    }
    num_r = (unsigned)sr * ws +
            (unsigned)dr * wd * inv_s / TA_PACK66_A2_WEIGHT_MAX;
    num_g = (unsigned)sg * ws +
            (unsigned)dg * wd * inv_s / TA_PACK66_A2_WEIGHT_MAX;
    num_b = (unsigned)sb * ws +
            (unsigned)db * wd * inv_s / TA_PACK66_A2_WEIGHT_MAX;
    return ta_sd_word((uint8_t)(num_r / out_w), (uint8_t)(num_g / out_w),
                      (uint8_t)(num_b / out_w),
                      ta_pack66_a2_from_weight(out_w));
}

/* ta_sd_blit -- Ta sd blit.
 * Arguments:
 *   dst: inout, ta_pack66_t *dst
 *   dw: in, uint16_t dw
 *   dh: in, uint16_t dh
 *   ox: in, int ox
 *   oy: in, int oy
 *   src: in, const ta_pack66_t *src
 *   sw: in, uint16_t sw
 *   sh: in, uint16_t sh
 * Returns: nothing. */
void ta_sd_blit(ta_pack66_t *dst, uint16_t dw, uint16_t dh, int ox, int oy,
                const ta_pack66_t *src, uint16_t sw, uint16_t sh) {
    uint16_t y;
    uint16_t x;

    if (dst == NULL || src == NULL) {
        return;
    }
    for (y = 0; y < sh; y++) {
        int dy = oy + (int)y;
        if (dy < 0 || dy >= (int)dh) {
            continue;
        }
        for (x = 0; x < sw; x++) {
            int dx = ox + (int)x;
            size_t di;
            ta_pack66_t px;

            if (dx < 0 || dx >= (int)dw) {
                continue;
            }
            px = src[(size_t)y * sw + x];
            di = (size_t)dy * dw + (size_t)dx;
            dst[di] = ta_sd_blend(dst[di], px);
        }
    }
}

/* decode_rlc_row -- Decode rlc row.
 * Arguments:
 *   row_words: in, const ta_sd_rlc_word_t *row_words
 *   n_words: in, unsigned n_words
 *   off_u: inout, uint8_t *off_u
 *   len_u: inout, uint8_t *len_u
 *   n_out: out, int *n_out
 * Returns: nothing. */
static void decode_rlc_row(const ta_sd_rlc_word_t *row_words, unsigned n_words,
                           uint8_t *off_u, uint8_t *len_u, int *n_out) {
    uint8_t bytes[TA_SD_RLC_N_MAX * 4];
    unsigned max_r;
    unsigned i;
    int n = 0;

    if (n_words == 0 || n_words > TA_SD_RLC_N_MAX) {
        *n_out = 0;
        return;
    }
    max_r = n_words * TA_SD_RLC_RANGES_PER_WORD;
    memcpy(bytes, row_words, (size_t)n_words * sizeof(ta_sd_rlc_word_t));
    for (i = 0; i < max_r; i++) {
        uint8_t ou = bytes[(size_t)i * 2u];
        uint8_t lu = bytes[(size_t)i * 2u + 1u];
        if (lu == 0) {
            continue;
        }
        off_u[n] = ou;
        len_u[n] = lu;
        n++;
    }
    *n_out = n;
}

/* count_transparent_in_spans -- Count transparent in spans.
 * Arguments:
 *   row: in, const ta_pack66_t *row
 *   w: in, uint16_t w
 *   off_u: in, const uint8_t *off_u
 *   len_u: in, const uint8_t *len_u
 *   nr: in, int nr
 * Returns: uint32_t. */
static uint32_t count_transparent_in_spans(const ta_pack66_t *row, uint16_t w,
                                           const uint8_t *off_u,
                                           const uint8_t *len_u, int nr) {
    uint32_t n = 0;
    int i;

    for (i = 0; i < nr; i++) {
        unsigned px0 = (unsigned)off_u[i] * 2u;
        unsigned pxn = px0 + (unsigned)len_u[i] * 2u;
        unsigned x;

        if (pxn > w) {
            pxn = w;
        }
        for (x = px0; x < pxn; x++) {
            if (row[x] == TA_PACK66_TRANSPARENT) {
                n++;
            }
        }
    }
    return n;
}

/* ta_sd_xy_sample_badness -- Ta sd xy sample badness.
 * Arguments:
 *   xy: inout, ta_sd_shape_t *xy
 * Returns: nothing. */
void ta_sd_xy_sample_badness(ta_sd_shape_t *xy) {
    ta_sd_rlc_word_t *rlc;
    unsigned rlc_n;
    unsigned max_r;
    uint16_t y;
    uint32_t ov = 0;
    uint32_t sl = 0;
    float ov_line;
    float sl_line;
    float n;

    if (xy == NULL || xy->tag != TA_SD_TAG_XY || xy->pixels == NULL ||
        xy->h == 0) {
        return;
    }
    rlc = ta_sd_xy_rlc(xy);
    if (rlc == NULL) {
        return;
    }
    rlc_n = ta_sd_rlc_n(xy);
    max_r = ta_sd_rlc_max_ranges(xy);
    for (y = 0; y < xy->h; y++) {
        uint8_t off_u[TA_SD_RLC_N_MAX * 2];
        uint8_t len_u[TA_SD_RLC_N_MAX * 2];
        int nr = 0;
        const ta_pack66_t *row =
            xy->pixels + (size_t)y * (size_t)xy->w;

        decode_rlc_row(rlc + (size_t)y * rlc_n, rlc_n, off_u, len_u, &nr);
        ov += count_transparent_in_spans(row, xy->w, off_u, len_u, nr);
        if ((unsigned)nr < max_r) {
            sl += max_r - (unsigned)nr;
        }
    }
    /* Mean per raster line for this paint. */
    ov_line = (float)ov / (float)xy->h;
    sl_line = (float)sl / (float)xy->h;
    xy->badness_paints++;
    n = (float)xy->badness_paints;
    /* Incremental mean across paints. */
    xy->badness_overflow_avg += (ov_line - xy->badness_overflow_avg) / n;
    xy->badness_slack_avg += (sl_line - xy->badness_slack_avg) / n;
}

/* ta_sd_badness_overflow -- Ta sd badness overflow.
 * Arguments:
 *   s: in, const ta_sd_shape_t *s
 * Returns: float. */
float ta_sd_badness_overflow(const ta_sd_shape_t *s) {
    return s == NULL ? 0.f : s->badness_overflow_avg;
}

/* ta_sd_badness_slack -- Ta sd badness slack.
 * Arguments:
 *   s: in, const ta_sd_shape_t *s
 * Returns: float. */
float ta_sd_badness_slack(const ta_sd_shape_t *s) {
    return s == NULL ? 0.f : s->badness_slack_avg;
}

/* ta_sd_format_badness_report -- Ta sd format badness report.
 * Arguments:
 *   dst: inout, char *dst
 *   cap: in, size_t cap
 * Returns: size_t. */
size_t ta_sd_format_badness_report(char *dst, size_t cap) {
    size_t used = 0;
    unsigned i;

    if (dst == NULL || cap == 0) {
        return 0;
    }
    dst[0] = '\0';
    if (ensure_tab() != 0) {
        return 0;
    }
    for (i = 0; i < TA_SD_SLOTS; i++) {
        ta_sd_shape_t *s = &g_tab[i];
        int n;
        size_t rem;

        if (s->tag != TA_SD_TAG_XY || s->badness_paints == 0) {
            continue;
        }
        rem = cap > used ? cap - used : 0;
        if (rem < 8) {
            break;
        }
        n = snprintf(dst + used, rem,
                     "%u ov/line=%.3f sl/line=%.3f paints=%u rlc_n=%u\n", i,
                     (double)ta_sd_badness_overflow(s),
                     (double)ta_sd_badness_slack(s),
                     (unsigned)s->badness_paints, ta_sd_rlc_n(s));
        if (n < 0) {
            break;
        }
        if ((size_t)n >= rem) {
            used = cap - 1;
            break;
        }
        used += (size_t)n;
    }
    return used;
}

/* ta_sd_xy_mark_full_dirty -- Ta sd xy mark full dirty.
 * Arguments:
 *   xy: inout, ta_sd_shape_t *xy
 * Returns: nothing. */
void ta_sd_xy_mark_full_dirty(ta_sd_shape_t *xy) {
    ta_sd_rlc_word_t *rlc;
    uint16_t y;
    uint8_t off[1];
    uint8_t len[1];
    unsigned lu;
    unsigned rlc_n;

    if (xy == NULL || xy->tag != TA_SD_TAG_XY) {
        return;
    }
    rlc = ta_sd_xy_rlc(xy);
    if (rlc == NULL) {
        return;
    }
    rlc_n = ta_sd_rlc_n(xy);
    off[0] = 0;
    lu = ((unsigned)xy->w + 1u) / 2u;
    if (lu > 255u) {
        lu = 255u;
    }
    if (lu == 0u) {
        lu = 1u;
    }
    len[0] = (uint8_t)lu;
    for (y = 0; y < xy->h; y++) {
        ta_sd_rlc_set_ranges(rlc + (size_t)y * rlc_n, rlc_n, off, len, 1);
    }
}

/* ta_sd_xy_rebuild_from_child -- Ta sd xy rebuild from child.
 * Arguments:
 *   xy_idx: in, unsigned xy_idx
 * Returns: int. */
int ta_sd_xy_rebuild_from_child(unsigned xy_idx) {
    ta_sd_shape_t *xy;
    ta_sd_shape_t *ch;
    size_t n;

    xy = ta_sd_get(xy_idx);
    if (xy == NULL || xy->tag != TA_SD_TAG_XY || xy->pixels == NULL) {
        return -1;
    }
    ch = ta_sd_get(xy->u.xy.child);
    if (ch == NULL || ch->tag != TA_SD_TAG_BITMAP || ch->pixels == NULL) {
        return -1;
    }
    n = (size_t)xy->w * (size_t)xy->h;
    memset(xy->pixels, 0, n * sizeof(ta_pack66_t));
    ta_sd_blit(xy->pixels, xy->w, xy->h, 0, 0, ch->pixels, ch->w, ch->h);
    xy->dirty = 1;
    return 0;
}

/* ta_sd_xy_blit_glass -- Ta sd xy blit glass.
 * Arguments:
 *   glass: inout, ta_pack66_t *glass
 *   gw: in, uint16_t gw
 *   gh: in, uint16_t gh
 *   xy_idx: in, unsigned xy_idx
 * Returns: nothing. */
void ta_sd_xy_blit_glass(ta_pack66_t *glass, uint16_t gw, uint16_t gh,
                         unsigned xy_idx) {
    ta_sd_shape_t *xy;
    ta_sd_rlc_word_t *rlc;
    uint16_t y;
    unsigned rlc_n;

    xy = ta_sd_get(xy_idx);
    if (glass == NULL || xy == NULL || xy->tag != TA_SD_TAG_XY ||
        xy->pixels == NULL) {
        return;
    }
    rlc = ta_sd_xy_rlc(xy);
    if (rlc == NULL) {
        return;
    }
    rlc_n = ta_sd_rlc_n(xy);
    for (y = 0; y < xy->h; y++) {
        uint8_t off_u[TA_SD_RLC_N_MAX * 2];
        uint8_t len_u[TA_SD_RLC_N_MAX * 2];
        int nr = 0;
        int i;

        decode_rlc_row(rlc + (size_t)y * rlc_n, rlc_n, off_u, len_u, &nr);
        for (i = 0; i < nr; i++) {
            unsigned px0 = (unsigned)off_u[i] * 2u;
            unsigned pxn = px0 + (unsigned)len_u[i] * 2u;
            unsigned x;

            if (pxn > xy->w) {
                pxn = xy->w;
            }
            for (x = px0; x < pxn; x++) {
                int dx = (int)xy->u.xy.x + (int)x;
                int dy = (int)xy->u.xy.y + (int)y;
                size_t di;
                ta_pack66_t src;

                if (dx < 0 || dy < 0 || dx >= (int)gw || dy >= (int)gh) {
                    continue;
                }
                di = (size_t)dy * gw + (size_t)dx;
                src = xy->pixels[(size_t)y * xy->w + x];
                glass[di] = ta_sd_blend(glass[di], src);
            }
        }
    }
    ta_sd_xy_sample_badness(xy);
}

/* ta_sd_glass_paint_xys -- Ta sd glass paint xys.
 * Arguments:
 *   glass: inout, ta_pack66_t *glass
 *   gw: in, uint16_t gw
 *   gh: in, uint16_t gh
 *   xy_idxs: in, const unsigned *xy_idxs
 *   n: in, size_t n
 * Returns: nothing. */
void ta_sd_glass_paint_xys(ta_pack66_t *glass, uint16_t gw, uint16_t gh,
                           const unsigned *xy_idxs, size_t n) {
    size_t i;

    if (glass == NULL || xy_idxs == NULL) {
        return;
    }
    for (i = 0; i < n; i++) {
        ta_sd_xy_blit_glass(glass, gw, gh, xy_idxs[i]);
    }
}

/* ta_sd_xy_push_dirty -- Ta sd xy push dirty.
 * Arguments:
 *   xy_idx: in, unsigned xy_idx
 *   push: in, ta_sd_push_rect_fn push
 *   ctx: inout, void *ctx
 * Returns: int. */
int ta_sd_xy_push_dirty(unsigned xy_idx, ta_sd_push_rect_fn push, void *ctx) {
    ta_sd_shape_t *xy;
    ta_sd_rlc_word_t *rlc;
    uint16_t y;
    int spans = 0;
    unsigned rlc_n;

    if (push == NULL) {
        return -1;
    }
    xy = ta_sd_get(xy_idx);
    if (xy == NULL || xy->tag != TA_SD_TAG_XY || xy->pixels == NULL) {
        return -1;
    }
    rlc = ta_sd_xy_rlc(xy);
    if (rlc == NULL) {
        return -1;
    }
    rlc_n = ta_sd_rlc_n(xy);
    /* One push per RLC range per raster (no coalesce). */
    for (y = 0; y < xy->h; y++) {
        uint8_t off_u[TA_SD_RLC_N_MAX * 2];
        uint8_t len_u[TA_SD_RLC_N_MAX * 2];
        int nr = 0;
        int i;

        decode_rlc_row(rlc + (size_t)y * rlc_n, rlc_n, off_u, len_u, &nr);
        for (i = 0; i < nr; i++) {
            unsigned px0 = (unsigned)off_u[i] * 2u;
            unsigned pxn = px0 + (unsigned)len_u[i] * 2u;
            int w;

            if (pxn > xy->w) {
                pxn = xy->w;
            }
            w = (int)pxn - (int)px0;
            if (w <= 0) {
                continue;
            }
            push((int)xy->u.xy.x + (int)px0, (int)xy->u.xy.y + (int)y, w, 1,
                 xy->pixels + (size_t)y * xy->w + px0, (int)xy->w, ctx);
            spans++;
        }
    }
    ta_sd_xy_sample_badness(xy);
    return spans;
}

/* ta_sd_xy_derive_rlc -- Ta sd xy derive rlc.
 * Arguments:
 *   xy: inout, ta_sd_shape_t *xy
 *   old_px: in, const ta_pack66_t *old_px
 *   new_px: in, const ta_pack66_t *new_px
 * Returns: nothing. */
void ta_sd_xy_derive_rlc(ta_sd_shape_t *xy, const ta_pack66_t *old_px,
                         const ta_pack66_t *new_px) {
    ta_sd_rlc_word_t *rlc;
    uint16_t y;
    unsigned rlc_n;
    int max_r;

    if (xy == NULL || xy->tag != TA_SD_TAG_XY || old_px == NULL ||
        new_px == NULL) {
        return;
    }
    rlc = ta_sd_xy_rlc(xy);
    if (rlc == NULL) {
        return;
    }
    rlc_n = ta_sd_rlc_n(xy);
    max_r = (int)ta_sd_rlc_max_ranges(xy);
    for (y = 0; y < xy->h; y++) {
        uint8_t off[64];
        uint8_t len[64];
        int n = 0;
        uint16_t x = 0;
        const ta_pack66_t *orow = old_px + (size_t)y * xy->w;
        const ta_pack66_t *nrow = new_px + (size_t)y * xy->w;

        while (x < xy->w) {
            if (orow[x] == nrow[x]) {
                x++;
                continue;
            }
            {
                uint16_t start = x;
                while (x < xy->w && orow[x] != nrow[x]) {
                    x++;
                }
                if (n < 64) {
                    /* store /2 units; clamp to 255 */
                    unsigned ou = start / 2u;
                    unsigned lu = (x - start) / 2u;
                    if (lu == 0) {
                        lu = 1;
                    }
                    if (ou > 255u) {
                        ou = 255u;
                    }
                    if (lu > 255u) {
                        lu = 255u;
                    }
                    off[n] = (uint8_t)ou;
                    len[n] = (uint8_t)lu;
                    n++;
                }
            }
        }
        n = ta_sd_rlc_merge_to_n(off, len, n, max_r);
        if (n < 0) {
            n = 0;
        }
        ta_sd_rlc_set_ranges(rlc + (size_t)y * rlc_n, rlc_n, off, len, n);
    }
}

/* mark_reachable -- Mark reachable.
 * Arguments:
 *   idx: in, unsigned idx
 *   mark: inout, uint8_t *mark
 * Returns: nothing. */
static void mark_reachable(unsigned idx, uint8_t *mark) {
    ta_sd_shape_t *s;
    unsigned a, b, c;

    if (idx == TA_SD_NONE || idx >= TA_SD_SLOTS || mark[idx]) {
        return;
    }
    mark[idx] = 1;
    s = &g_tab[idx];
    if (s->tag == TA_SD_TAG_COMPOSITE) {
        ta_sd_unpack3(s->u.composite.refs, &a, &b, &c);
        mark_reachable(a, mark);
        mark_reachable(b, mark);
        mark_reachable(c, mark);
    } else if (s->tag == TA_SD_TAG_XY) {
        mark_reachable(s->u.xy.child, mark);
    }
}

/* ta_sd_gc -- Ta sd gc.
 * Arguments:
 *   root: in, unsigned root
 * Returns: int. */
int ta_sd_gc(unsigned root) {
    uint8_t mark[TA_SD_SLOTS];
    unsigned remap[TA_SD_SLOTS];
    unsigned i;
    unsigned dst;
    unsigned new_root;

    if (ensure_tab() != 0) {
        return -1;
    }
    memset(mark, 0, sizeof(mark));
    for (i = 0; i < TA_SD_SLOTS; i++) {
        remap[i] = i;
    }
    /* Locked assets always live. */
    for (i = 1; i <= TA_SD_LOCKED_MAX && i < TA_SD_SLOTS; i++) {
        if (g_tab[i].tag != TA_SD_TAG_NONE) {
            mark[i] = 1;
        }
    }
    mark_reachable(root, mark);

    /* Free unmarked above locked region. */
    for (i = TA_SD_LOCKED_MAX + 1; i < TA_SD_SLOTS; i++) {
        if (!mark[i] && g_tab[i].tag != TA_SD_TAG_NONE) {
            ta_sd_free(i);
        }
    }

    /* Compact into region above locked; build remap. */
    dst = TA_SD_LOCKED_MAX + 1;
    for (i = TA_SD_LOCKED_MAX + 1; i < TA_SD_SLOTS; i++) {
        if (g_tab[i].tag == TA_SD_TAG_NONE) {
            continue;
        }
        if (i != dst) {
            g_tab[dst] = g_tab[i];
            memset(&g_tab[i], 0, sizeof(g_tab[i]));
            g_tab[i].tag = TA_SD_TAG_NONE;
        }
        remap[i] = dst;
        dst++;
    }

    /* Rewrite child refs for survivors above locked. */
    for (i = TA_SD_LOCKED_MAX + 1; i < TA_SD_SLOTS; i++) {
        ta_sd_shape_t *s = &g_tab[i];
        unsigned x, y, z;

        if (s->tag == TA_SD_TAG_COMPOSITE) {
            ta_sd_unpack3(s->u.composite.refs, &x, &y, &z);
            s->u.composite.refs =
                ta_sd_pack3(remap[x], remap[y], remap[z]);
        } else if (s->tag == TA_SD_TAG_XY) {
            s->u.xy.child = (uint16_t)remap[s->u.xy.child];
        }
    }
    new_root = remap[root];
    (void)new_root;
    return 0;
}
