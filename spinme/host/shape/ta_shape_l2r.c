#include "ta_shape_l2r.h"

#include <string.h>

/* bits_per_idx -- Bits per idx.
 * Arguments:
 *   tag: in, int tag
 * Returns: int. */
static int bits_per_idx(int tag) {
    switch (tag) {
    case TA_PACK_TAG_3x10:
        return 10;
    case TA_PACK_TAG_4x7:
        return 7;
    case TA_PACK_TAG_5x6:
        return 6;
    case TA_PACK_TAG_6x5:
        return 5;
    default:
        return -1;
    }
}

/* idxs_per_word -- Idxs per word.
 * Arguments:
 *   tag: in, int tag
 * Returns: int. */
static int idxs_per_word(int tag) {
    switch (tag) {
    case TA_PACK_TAG_3x10:
        return 3;
    case TA_PACK_TAG_4x7:
        return 4;
    case TA_PACK_TAG_5x6:
        return 5;
    case TA_PACK_TAG_6x5:
        return 6;
    default:
        return -1;
    }
}

/* ta_shapepack_encode -- Ta shapepack encode.
 * Arguments:
 *   out: out, uint32_t *out
 *   out_cap: in, size_t out_cap
 *   out_n: out, size_t *out_n
 *   idxs: in, const unsigned *idxs
 *   n: in, size_t n
 *   tag: in, int tag
 * Returns: int. */
int ta_shapepack_encode(uint32_t *out, size_t out_cap, size_t *out_n,
                        const unsigned *idxs, size_t n, int tag) {
    int bpi;
    int ipw;
    size_t i;
    size_t wcount = 0;

    bpi = bits_per_idx(tag);
    ipw = idxs_per_word(tag);
    if (bpi < 0 || out == NULL || out_n == NULL || (n > 0 && idxs == NULL)) {
        return -1;
    }
    i = 0;
    while (i < n) {
        uint32_t word = ((uint32_t)tag & 3u) << 30;
        int slot;

        if (wcount >= out_cap) {
            return -1;
        }
        for (slot = 0; slot < ipw && i < n; slot++, i++) {
            unsigned mask = (1u << (unsigned)bpi) - 1u;
            if (idxs[i] > mask) {
                return -1;
            }
            word |= ((uint32_t)(idxs[i] & mask)) << (unsigned)(slot * bpi);
        }
        out[wcount++] = word;
    }
    /* Terminator: tag word with all idxs zero. */
    if (wcount >= out_cap) {
        return -1;
    }
    out[wcount++] = ((uint32_t)tag & 3u) << 30;
    *out_n = wcount;
    return 0;
}

/* Count the index positions stored in one packed word.
 * Arguments:
 *   word: in, packed word; its top 2 bits choose the index width
 * Returns: number of index positions in the word. */
unsigned ta_count_shapepack_word_slots(uint32_t word)
{
    int tag = (int)((word >> 30) & 3u);
    int ipw = idxs_per_word(tag);

    if (ipw < 0) {
        return 0u;
    }
    return (unsigned)ipw;
}

/* Read one index position from one packed word, without writing an array.
 * Arguments:
 *   word: in, packed word
 *   slot: in, position inside the word, starting at 0
 * Returns: the shape index at that position, or 0 if slot is out of range. */
unsigned ta_get_shapepack_word_index(uint32_t word, unsigned slot)
{
    int tag = (int)((word >> 30) & 3u);
    int bpi = bits_per_idx(tag);
    unsigned slots = ta_count_shapepack_word_slots(word);
    unsigned mask;

    if (bpi < 0 || slot >= slots) {
        return 0u;
    }
    mask = (1u << (unsigned)bpi) - 1u;
    return (unsigned)((word >> (slot * (unsigned)bpi)) & mask);
}

/* Tell whether every index stored in one packed word is 0.
 * Arguments:
 *   word: in, packed word
 * Returns: 1 if every index in the word is 0, otherwise 0. */
int ta_check_shapepack_word_empty(uint32_t word)
{
    unsigned slots = ta_count_shapepack_word_slots(word);
    unsigned slot;

    for (slot = 0u; slot < slots; slot++) {
        if (ta_get_shapepack_word_index(word, slot) != 0u) {
            return 0;
        }
    }
    return 1;
}

/* shapepack_word_layout -- Shapepack word layout.
 * Arguments:
 *   word: in, uint32_t word
 *   bpi: inout, unsigned *bpi
 *   ipw: inout, unsigned *ipw
 * Returns: nothing. */
static void shapepack_word_layout(uint32_t word, unsigned *bpi, unsigned *ipw) {
    unsigned tag = (word >> 30) & 3u;

    if (tag == 3u) {
        *bpi = 10u;
        *ipw = 3u;
    } else if (tag == 2u) {
        *bpi = 7u;
        *ipw = 4u;
    } else if (tag == 1u) {
        *bpi = 6u;
        *ipw = 5u;
    } else {
        *bpi = 5u;
        *ipw = 6u;
    }
}

/* ta_shapepack_word_ends -- Ta shapepack word ends.
 * Arguments:
 *   word: in, uint32_t word
 * Returns: int. */
int ta_shapepack_word_ends(uint32_t word) {
    unsigned bpi;
    unsigned ipw;
    unsigned mask;
    unsigned last;

    shapepack_word_layout(word, &bpi, &ipw);
    mask = (1u << bpi) - 1u;
    /* Only the last index in the word decides the end of the list. */
    last = (word >> ((ipw - 1u) * bpi)) & mask;
    return last == TA_SHAPEPACK_END;
}

/* ta_shape_l2r_compute_size -- Ta shape l2r compute size.
 * Arguments:
 *   l2r: inout, ta_shape_l2r_t *l2r
 * Returns: int. */
int ta_shape_l2r_compute_size(ta_shape_l2r_t *l2r) {
    size_t i;
    size_t wi;
    int wsum = 0;
    int hmax = 0;
    size_t item = 0;

    if (l2r == NULL || l2r->pack == NULL) {
        return -1;
    }
    wi = 0;
    for (;;) {
        size_t got = ta_count_shapepack_word_slots(l2r->pack[wi]);
        for (i = 0; i < got; i++) {
            ta_shape_bitmap_t *ch;
            int kern = 0;

            unsigned child_idx = ta_get_shapepack_word_index(l2r->pack[wi], (unsigned)i);

            if (child_idx == 0) {
                continue;
            }
            ch = ta_shape_table_get(child_idx);
            if (ch == NULL) {
                return -1;
            }
            wsum += (int)ch->w;
            if ((int)ch->h > hmax) {
                hmax = (int)ch->h;
            }
            if (l2r->kernings != NULL && item < l2r->n_items) {
                kern = (int)l2r->kernings[item];
            }
            wsum += kern;
            item++;
        }
        /* End when the last index in this word is 0. */
        if (ta_shapepack_word_ends(l2r->pack[wi])) {
            break;
        }
        wi++;
    }
    l2r->w = (uint16_t)(wsum < 0 ? 0 : wsum);
    l2r->h = (uint16_t)hmax;
    return 0;
}
