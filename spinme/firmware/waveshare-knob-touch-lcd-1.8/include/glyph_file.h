#pragma once

#include <stdint.h>

#include "layout_box.h"

/* glyphs.bin, little-endian, mapped from flash (no RAM copy):
 * u32 magic 'GLY1', version, count, height,
 * letter_hshim, word_hshim, line_vshim, section_vshim,
 * index_off, reserved.
 * index: count * (u32 key, u32 offset)
 * record: u32 key, i16 x, i16 y, u16 w, u16 h, rgba[w*h*4]
 * Keep this in step with screenmock/glyphfile.py.
 */

/* Map the linked glyph file. Pixels stay in the flash mapping.
 * Arguments: none.
 * Returns: bool. */
bool glyph_file_mmap(void);

/* glyph_body_h -- Glyph body h.
 * Arguments: none.
 * Returns: int. */
int glyph_body_h(void);
/* Zero-area boxes. Horizontal shims have height 0. Vertical shims have width 0.
 * Arguments: none.
 * Returns: LayBox. */
LayBox glyph_letter_hshim(void);
/* glyph_word_hshim -- Glyph word hshim.
 * Arguments: none.
 * Returns: LayBox. */
LayBox glyph_word_hshim(void);
/* glyph_line_vshim -- Glyph line vshim.
 * Arguments: none.
 * Returns: LayBox. */
LayBox glyph_line_vshim(void);
/* glyph_section_vshim -- Glyph section vshim.
 * Arguments: none.
 * Returns: LayBox. */
LayBox glyph_section_vshim(void);

/* One line: glyph boxes and the shims between them.
 * rgba[i] is null for a shim. Returns the item count, or 0 if nothing to draw.
 * Arguments:
 *   s: in, const char *s
 *   boxes: inout, LayBox *boxes
 *   rgba: in, const uint8_t **rgba
 *   cap: in, int cap
 * Returns: int. */
int glyph_line_items(const char *s, LayBox *boxes, const uint8_t **rgba, int cap);

/* l2r of those items, bottom-aligned. Returns 0 when the line has no glyphs.
 * Arguments:
 *   s: in, const char *s
 *   w: inout, int *w
 *   h: inout, int *h
 * Returns: int. */
int glyph_line_size(const char *s, int *w, int *h);
