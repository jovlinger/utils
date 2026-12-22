/* ShapeL2R + shapepack (idx packing tags 11/10/01/00). */
#ifndef SPINME_TA_SHAPE_L2R_H
#define SPINME_TA_SHAPE_L2R_H

#include "ta_uilayout.h"

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif
enum {
    TA_SHAPE_TAG_L2R = 2
};

/* Word tag in top 2 bits: packing density. */
enum {
    TA_PACK_TAG_3x10 = 3, /* 11: three 10-bit idxs */
    TA_PACK_TAG_4x7 = 2,  /* 10: four 7-bit idxs */
    TA_PACK_TAG_5x6 = 1,  /* 01: five 6-bit idxs */
    TA_PACK_TAG_6x5 = 0   /* 00: six 5-bit idxs */
};

#define TA_SHAPEPACK_END 0u /* zero idx terminator in unpacked stream */

typedef struct ta_shape_l2r {
    uint8_t tag; /* TA_SHAPE_TAG_L2R */
    uint8_t dirty;
    uint16_t w;
    uint16_t h;
    ta_pack66_t *pixels; /* optional bake target; may be NULL until phase1 */
    const uint32_t *pack; /* zero-terminated pack words (last word may pad) */
    const int8_t *kernings; /* signed 4-bit stored as int8 per item */
    size_t n_items;         /* unpacked item count (excl terminator) */
} ta_shape_l2r_t;

/* Pack idxs into words with chosen tag; writes *out_n words; -1 on overflow.
 * Arguments:
 *   out: out, uint32_t *out
 *   out_cap: in, size_t out_cap
 *   out_n: out, size_t *out_n
 *   idxs: in, const unsigned *idxs
 *   n: in, size_t n
 *   tag: in, int tag
 * Returns: int. */
int ta_shapepack_encode(uint32_t *out, size_t out_cap, size_t *out_n,
                        const unsigned *idxs, size_t n, int tag);

/* Count the index positions stored in one packed word.
 * The packed word stays packed; no index array is written.
 * Arguments:
 *   word: in, packed word; its top 2 bits choose the index width
 * Returns: number of index positions in the word, 3, 4, 5, or 6. */
unsigned ta_count_shapepack_word_slots(uint32_t word);

/* Read one index position from one packed word.
 * Arguments:
 *   word: in, packed word
 *   slot: in, position inside the word, starting at 0
 * Returns: the shape index at that position, including 0. Returns 0 if
 * slot is past the positions stored in the word. */
unsigned ta_get_shapepack_word_index(uint32_t word, unsigned slot);

/* Tell whether every index stored in one packed word is 0.
 * Arguments:
 *   word: in, packed word
 * Returns: 1 if every index in the word is 0, otherwise 0. */
int ta_check_shapepack_word_empty(uint32_t word);

/* 1 if the last index stored in this word is 0, so the shape list ends here.
 * Only the last index counts. Python twin: shapepack_word_ends.
 * Arguments:
 *   word: in, packed word
 * Returns: 1 if the word ends the list, otherwise 0. */
int ta_shapepack_word_ends(uint32_t word);

/* Compute w/h from child bitmaps + kernings; sets l2r->w/h.
 * Arguments:
 *   l2r: inout, ta_shape_l2r_t *l2r
 * Returns: int. */
int ta_shape_l2r_compute_size(ta_shape_l2r_t *l2r);

#ifdef __cplusplus
}
#endif
#endif
