/* Outline / solid chrome icons (play, pause, up, down) in pack66. */
#ifndef SPINME_TA_CHROME_ICONS_H
#define SPINME_TA_CHROME_ICONS_H

#include "ta_uilayout.h"

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Play/pause at panel center (3x prior 30px). Nav is smaller (see NAV_PX). */
#define TA_CHROME_ICON_PX 90
/* Up/down at 12 oclock: 2/3 of play (play was 150% of this required size). */
#define TA_CHROME_NAV_PX 60
/* Transport ink: same 0/25/50/100% a2 as glyphs. Pending=25%, settled=50%
 * so track text shows through; nav solids use 100%. */
#define TA_CHROME_A2_PENDING 1
#define TA_CHROME_A2_SETTLED 2
#define TA_CHROME_A2_OPAQUE 3

/* Clear to transparent, then stroke/fill. All operate on w*w buffers.
 * body_a2 is the pack66 a2 for solid coverage (fringe stays softer). */
void ta_chrome_icon_clear(ta_pack66_t *px, uint16_t w);
void ta_chrome_icon_play_outline(ta_pack66_t *px, uint16_t w, uint8_t body_a2);
void ta_chrome_icon_pause_outline(ta_pack66_t *px, uint16_t w, uint8_t body_a2);
void ta_chrome_icon_up_solid(ta_pack66_t *px, uint16_t w);
void ta_chrome_icon_down_solid(ta_pack66_t *px, uint16_t w);

#ifdef __cplusplus
}
#endif

#endif
