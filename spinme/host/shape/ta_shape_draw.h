/* Tagged-union shape table + XY RLC glass path (todo:6bc4b036 Draw reshape). */
#ifndef SPINME_TA_SHAPE_DRAW_H
#define SPINME_TA_SHAPE_DRAW_H

#include "ta_uilayout.h"

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define TA_SD_SLOTS 1024
#define TA_SD_NONE 0u
#define TA_SD_LOCKED_MAX 127u /* indices 1..127 locked assets; never GC into */
#define TA_SD_RLC_N 2         /* default RLC words per row (4 ranges) */
#define TA_SD_RLC_N_MAX 8     /* hard cap on per-shape rlc_n */
#define TA_SD_RLC_RANGES_PER_WORD 2u
#define TA_SD_BADNESS_WINDOW 100u /* paints before rolling avg snapshot */
#define TA_SD_REF_BITS 10
#define TA_SD_REF_MASK ((1u << TA_SD_REF_BITS) - 1u)

enum {
    TA_SD_TAG_NONE = 0,
    TA_SD_TAG_BITMAP = 1,
    TA_SD_TAG_COMPOSITE = 2, /* up to 3 child refs via 3x10 pack */
    TA_SD_TAG_XY = 3         /* absolute place; only tag that reaches glass */
};

/* One RLC word: four bytes off1,len1,off2,len2 in /2 units (0 len = null). */
typedef uint32_t ta_sd_rlc_word_t;

typedef struct ta_sd_shape {
    uint8_t tag;
    uint8_t dirty;
    /*
     * XY layout metadata (not packed into w/h -- those stay pixel geometry).
     * rlc_n: RLC words per raster; 0 means TA_SD_RLC_N. Trailer is h*rlc_n
     * words after the w*h pixmap.
     */
    uint8_t rlc_n;
    uint8_t _pad_rlc;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels; /* owned; NULL if none. XY: w*h words then rlc. */
    /*
     * TeX-style badness (XY): mean per raster line (float).
     * 47 transparent px on one line is bad; 47 across 512 lines is ~0.09/line.
     */
    float badness_overflow_avg;
    float badness_slack_avg;
    uint32_t badness_paints;
    union {
        struct {
            uint32_t refs; /* 2 tag bits + 3x10 child idxs (tag=3 => 3x10) */
        } composite;
        struct {
            uint16_t child;
            int16_t x;
            int16_t y;
        } xy;
    } u;
} ta_sd_shape_t;

/* ta_sd_reset -- Ta sd reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_sd_reset(void);
/* ta_sd_get -- Ta sd get.
 * Arguments:
 *   idx: in, unsigned idx
 * Returns: ta_sd_shape_t *. */
ta_sd_shape_t *ta_sd_get(unsigned idx);

/* Pack/unpack exactly 3x10-bit refs in low 30 bits (top 2 = 11b tag).
 * Arguments:
 *   a: in, unsigned a
 *   b: in, unsigned b
 *   c: in, unsigned c
 * Returns: uint32_t. */
uint32_t ta_sd_pack3(unsigned a, unsigned b, unsigned c);
/* ta_sd_unpack3 -- Ta sd unpack3.
 * Arguments:
 *   word: in, uint32_t word
 *   a: inout, unsigned *a
 *   b: inout, unsigned *b
 *   c: inout, unsigned *c
 * Returns: nothing. */
void ta_sd_unpack3(uint32_t word, unsigned *a, unsigned *b, unsigned *c);

/*
 * Alloc bitmap pixels (and XY RLC trailer). Frees prior. Returns 0 ok.
 * For XY, pixels layout = w*h pack66 + h*rlc_n rlc words (default rlc_n).

 * Arguments:
 *   idx: in, unsigned idx
 *   tag: in, uint8_t tag
 *   w: in, uint16_t w
 *   h: in, uint16_t h
 * Returns: int. */
int ta_sd_alloc_bitmap(unsigned idx, uint8_t tag, uint16_t w, uint16_t h);
/* Like alloc_bitmap; for XY, rlc_n_words 0 => TA_SD_RLC_N.
 * Arguments:
 *   idx: in, unsigned idx
 *   tag: in, uint8_t tag
 *   w: in, uint16_t w
 *   h: in, uint16_t h
 *   rlc_n_words: in, uint8_t rlc_n_words
 * Returns: int. */
int ta_sd_alloc_bitmap_rlc(unsigned idx, uint8_t tag, uint16_t w, uint16_t h,
                           uint8_t rlc_n_words);
/* ta_sd_free -- Ta sd free.
 * Arguments:
 *   idx: in, unsigned idx
 * Returns: nothing. */
void ta_sd_free(unsigned idx);

/* ta_sd_rlc_n -- Ta sd rlc n.
 * Arguments:
 *   s: in, const ta_sd_shape_t *s
 * Returns: unsigned. */
unsigned ta_sd_rlc_n(const ta_sd_shape_t *s);
/* ta_sd_rlc_max_ranges -- Ta sd rlc max ranges.
 * Arguments:
 *   s: in, const ta_sd_shape_t *s
 * Returns: unsigned. */
unsigned ta_sd_rlc_max_ranges(const ta_sd_shape_t *s);

/* RLC helpers: units are /2 (pixel_off = unit*2).
 * Arguments:
 *   row_words: inout, ta_sd_rlc_word_t *row_words
 *   n_words: in, unsigned n_words
 * Returns: nothing. */
void ta_sd_rlc_clear_row(ta_sd_rlc_word_t *row_words, unsigned n_words);
/* ta_sd_rlc_set_ranges -- Ta sd rlc set ranges.
 * Arguments:
 *   row_words: inout, ta_sd_rlc_word_t *row_words
 *   n_words: in, unsigned n_words
 *   off_u: in, const uint8_t *off_u
 *   len_u: in, const uint8_t *len_u
 *   n_in: in, int n_in
 * Returns: int. */
int ta_sd_rlc_set_ranges(ta_sd_rlc_word_t *row_words, unsigned n_words,
                         const uint8_t *off_u, const uint8_t *len_u, int n_in);
/* Merge ranges until <= max_out; sorted non-overlapping.
 * Arguments:
 *   off_u: inout, uint8_t *off_u
 *   len_u: inout, uint8_t *len_u
 *   n_in: in, int n_in
 *   max_out: in, int max_out
 * Returns: int. */
int ta_sd_rlc_merge_to_n(uint8_t *off_u, uint8_t *len_u, int n_in, int max_out);

/* ta_sd_xy_rlc -- Ta sd xy rlc.
 * Arguments:
 *   xy: inout, ta_sd_shape_t *xy
 * Returns: ta_sd_rlc_word_t *. */
ta_sd_rlc_word_t *ta_sd_xy_rlc(ta_sd_shape_t *xy);

/*
 * Sample current RLC vs pixmap into shape badness (mean per line):
 * - overflow: fully transparent pixels inside combined RLC / h
 * - slack: unused range slots / h
 * Running mean across paints (float).

 * Arguments:
 *   xy: inout, ta_sd_shape_t *xy
 * Returns: nothing. */
void ta_sd_xy_sample_badness(ta_sd_shape_t *xy);

/* Mean-per-line averages (0 if no samples yet).
 * Arguments:
 *   s: in, const ta_sd_shape_t *s
 * Returns: float. */
float ta_sd_badness_overflow(const ta_sd_shape_t *s);
/* ta_sd_badness_slack -- Ta sd badness slack.
 * Arguments:
 *   s: in, const ta_sd_shape_t *s
 * Returns: float. */
float ta_sd_badness_slack(const ta_sd_shape_t *s);

/* One line per XY with samples: "idx ov=.. sl=.. paints=.. rlc_n=.."
 * Arguments:
 *   dst: inout, char *dst
 *   cap: in, size_t cap
 * Returns: size_t. */
size_t ta_sd_format_badness_report(char *dst, size_t cap);

/*
 * pack66 blend (one rule for all pixmaps):
 * - TRANSPARENT (0,0,0,a2=0) only => skip
 * - a2==0 and RGB nonzero => clamped additive (not used by glyphs)
 * - a2 1 / 2 / 3 => 25% / 50% / 100% src-over (glyph AA, chrome, shapes)
 * - dst TRANSPARENT => keep src (do not resolve soft a2 vs black)
 * Album art is a2=3; glyphs emit TRANSPARENT holes + a2 1..3 ink only.

 * Arguments:
 *   r6: in, uint8_t r6
 *   g6: in, uint8_t g6
 *   b6: in, uint8_t b6
 *   a2: in, uint8_t a2
 * Returns: ta_pack66_t. */
ta_pack66_t ta_sd_word(uint8_t r6, uint8_t g6, uint8_t b6, uint8_t a2);

/* ta_sd_blend -- Ta sd blend.
 * Arguments:
 *   dst: in, ta_pack66_t dst
 *   src: in, ta_pack66_t src
 * Returns: ta_pack66_t. */
ta_pack66_t ta_sd_blend(ta_pack66_t dst, ta_pack66_t src);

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
                const ta_pack66_t *src, uint16_t sw, uint16_t sh);

/* Compare old/new child rows into XY RLC (n=2 words/row).
 * Arguments:
 *   xy: inout, ta_sd_shape_t *xy
 *   old_px: in, const ta_pack66_t *old_px
 *   new_px: in, const ta_pack66_t *new_px
 * Returns: nothing. */
void ta_sd_xy_derive_rlc(ta_sd_shape_t *xy, const ta_pack66_t *old_px,
                         const ta_pack66_t *new_px);

/* Mark every row fully dirty (full width in /2 units, clamped).
 * Arguments:
 *   xy: inout, ta_sd_shape_t *xy
 * Returns: nothing. */
void ta_sd_xy_mark_full_dirty(ta_sd_shape_t *xy);

/* Clear XY pixmap and blit child BITMAP into it (0,0). 0 ok.
 * Arguments:
 *   xy_idx: in, unsigned xy_idx
 * Returns: int. */
int ta_sd_xy_rebuild_from_child(unsigned xy_idx);

/*
 * Glass write: only XYShape reaches the glass. Blend RLC dirty spans of xy
 * onto glass at (xy.x, xy.y). Empty RLC => no-op.

 * Arguments:
 *   glass: inout, ta_pack66_t *glass
 *   gw: in, uint16_t gw
 *   gh: in, uint16_t gh
 *   xy_idx: in, unsigned xy_idx
 * Returns: nothing. */
void ta_sd_xy_blit_glass(ta_pack66_t *glass, uint16_t gw, uint16_t gh,
                         unsigned xy_idx);

/* Farthest -> nearest: blit each XY's dirty spans.
 * Arguments:
 *   glass: inout, ta_pack66_t *glass
 *   gw: in, uint16_t gw
 *   gh: in, uint16_t gh
 *   xy_idxs: in, const unsigned *xy_idxs
 *   n: in, size_t n
 * Returns: nothing. */
void ta_sd_glass_paint_xys(ta_pack66_t *glass, uint16_t gw, uint16_t gh,
                           const unsigned *xy_idxs, size_t n);

/*
 * Device/host push seam: for each dirty RLC span call push(x,y,w,h,px,stride).
 * Pixels are the XY bitmap (precomposed); no further blend.
 */
typedef void (*ta_sd_push_rect_fn)(int x, int y, int w, int h,
                                   const ta_pack66_t *px, int stride_px,
                                   void *ctx);
/* ta_sd_xy_push_dirty -- Ta sd xy push dirty.
 * Arguments:
 *   xy_idx: in, unsigned xy_idx
 *   push: in, ta_sd_push_rect_fn push
 *   ctx: inout, void *ctx
 * Returns: int. */
int ta_sd_xy_push_dirty(unsigned xy_idx, ta_sd_push_rect_fn push, void *ctx);

/* Stop-the-world tracing compacting GC. root kept; never into 1..LOCKED_MAX.
 * Arguments:
 *   root: in, unsigned root
 * Returns: int. */
int ta_sd_gc(unsigned root);

#ifdef __cplusplus
}
#endif
#endif
