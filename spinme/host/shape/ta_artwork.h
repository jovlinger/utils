/* Artwork path: calm post-filter, default-art suppress, album-change one-shots. */
#ifndef SPINME_TA_ARTWORK_H
#define SPINME_TA_ARTWORK_H

#include "ta_event.h"

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define TA_ART_DEFAULT_FP 0xDEC0ADu /* stand-in fingerprint for default art */

/* Target lores edge for calm decode / downscale (square). */
#define TA_ART_LORES 90

/* Q8: 256 == 1.0 */
#define TA_ART_Q8_ONE 256

/*
 * Calm: when min(w,h) >= TA_ART_LORES, box-down to LORESxLORES, Q8 quadratic
 * B-spline 2D uprez back, light desat. Smaller buffers keep a 3x3 box+desat.

 * Arguments:
 *   rgba: inout, uint8_t *rgba
 *   w: in, size_t w
 *   h: in, size_t h
 * Returns: nothing. */
void ta_artwork_calm_rgba(uint8_t *rgba, size_t w, size_t h);

/* Box-average downsample RGBA8888. dst must hold dw*dh*4. Returns 0 or -1.
 * Arguments:
 *   src: in, const uint8_t *src
 *   sw: in, size_t sw
 *   sh: in, size_t sh
 *   dst: inout, uint8_t *dst
 *   dw: in, size_t dw
 *   dh: in, size_t dh
 * Returns: int. */
int ta_artwork_box_down(const uint8_t *src, size_t sw, size_t sh, uint8_t *dst,
                        size_t dw, size_t dh);

/*
 * Separable quadratic B-spline uprez (Q8 weights). Soft reconstruction for
 * calm base. dst must hold dw*dh*4. Returns 0 or -1.

 * Arguments:
 *   src: in, const uint8_t *src
 *   sw: in, size_t sw
 *   sh: in, size_t sh
 *   dst: inout, uint8_t *dst
 *   dw: in, size_t dw
 *   dh: in, size_t dh
 * Returns: int. */
int ta_artwork_q8_quad_uprez(const uint8_t *src, size_t sw, size_t sh,
                             uint8_t *dst, size_t dw, size_t dh);

/* Sum of squared RGB diffs over n_px pixels (alpha ignored).
 * Arguments:
 *   a: in, const uint8_t *a
 *   b: in, const uint8_t *b
 *   n_px: in, size_t n_px
 * Returns: uint64_t. */
uint64_t ta_artwork_rgb_sumsq(const uint8_t *a, const uint8_t *b, size_t n_px);

/* Returns 1 if fingerprint matches suppressed default art.
 * Arguments:
 *   fingerprint: in, uint32_t fingerprint
 * Returns: int. */
int ta_artwork_is_default(uint32_t fingerprint);

/* Cheap FNV-1a over w/h + every 16th pixel RGB (alpha ignored).
 * Arguments:
 *   rgba: in, const uint8_t *rgba
 *   w: in, size_t w
 *   h: in, size_t h
 * Returns: uint32_t. */
uint32_t ta_artwork_fingerprint_rgba(const uint8_t *rgba, size_t w, size_t h);

/* 1 if Volumio path looks like stock/busy/default cover (URL heuristic).
 * Arguments:
 *   path: in, const char *path
 * Returns: int. */
int ta_artwork_path_looks_default(const char *path);

/*
 * On album change: arm Scheduler oneshots for proactive poll and
 * time-remaining refresh. dst receives NET_POLL / DRAW_UPDATE.

 * Arguments:
 *   net_dst: in, const char *net_dst
 *   draw_dst: in, const char *draw_dst
 *   session: in, ta_session_id_t session
 *   time_remain_ms: in, uint32_t time_remain_ms
 * Returns: int. */
int ta_artwork_on_album_change(const char *net_dst, const char *draw_dst,
                               ta_session_id_t session, uint32_t time_remain_ms);

#ifdef __cplusplus
}
#endif

#endif
