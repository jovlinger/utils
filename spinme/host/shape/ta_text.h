/* Text constructor: ascii -> ShapeL2R via glyph ShapeBitMaps. */
#ifndef SPINME_TA_TEXT_H
#define SPINME_TA_TEXT_H

#include "ta_shape_l2r.h"

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif
/* Glyph map: ascii 32..126 -> shape idx; 0 means missing. */
typedef struct ta_glyph_map {
    unsigned idx[95]; /* ascii - 32 */
} ta_glyph_map_t;

/* ta_glyph_map_clear -- Ta glyph map clear.
 * Arguments:
 *   m: inout, ta_glyph_map_t *m
 * Returns: nothing. */
void ta_glyph_map_clear(ta_glyph_map_t *m);
/* ta_glyph_map_set -- Ta glyph map set.
 * Arguments:
 *   m: inout, ta_glyph_map_t *m
 *   ch: in, char ch
 *   shape_idx: in, unsigned shape_idx
 * Returns: int. */
int ta_glyph_map_set(ta_glyph_map_t *m, char ch, unsigned shape_idx);

/*
 * Build L2R from ascii. Encodes shapepack into pack_buf; kernings all 0
 * unless kern_table non-NULL (indexed by ascii-32). Fills *out.

 * Arguments:
 *   out: out, ta_shape_l2r_t *out
 *   ascii: in, const char *ascii
 *   glyphs: in, const ta_glyph_map_t *glyphs
 *   kern_table: in, const int8_t *kern_table
 *   pack_buf: inout, uint32_t *pack_buf
 *   pack_cap: in, size_t pack_cap
 *   kern_buf: inout, int8_t *kern_buf
 *   kern_cap: in, size_t kern_cap
 * Returns: int. */
int ta_text_build(ta_shape_l2r_t *out, const char *ascii,
                  const ta_glyph_map_t *glyphs, const int8_t *kern_table,
                  uint32_t *pack_buf, size_t pack_cap, int8_t *kern_buf,
                  size_t kern_cap);

#ifdef __cplusplus
}
#endif
#endif
