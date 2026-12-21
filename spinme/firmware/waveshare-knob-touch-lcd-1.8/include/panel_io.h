#pragma once

#include <stddef.h>
#include <stdint.h>

#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

/* panel_begin -- Panel begin.
 * Arguments: none.
 * Returns: bool. */
bool panel_begin(void);
/* Two PSRAM frames. Draw calls land in the back frame until panel_present.
 * Arguments: none.
 * Returns: bool. */
bool panel_buffers_begin(void);
/* One straight-alpha RGBA8888 span, RGB only (alpha is not blended here).
 * row points at the first pixel, 4 bytes each.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   row: in, const uint8_t *row
 * Returns: nothing. */
void panel_push_rgba_span(int x, int y, int w, const uint8_t *row);
/* panel_present -- Panel present.
 * Arguments: none.
 * Returns: nothing. */
void panel_present(void);
/* panel_cmd -- Panel cmd.
 * Arguments:
 *   cmd: in, uint8_t cmd
 *   data: in, const uint8_t *data
 *   len: in, size_t len
 * Returns: nothing. */
void panel_cmd(uint8_t cmd, const uint8_t *data, size_t len);
/* panel_fill_screen -- Panel fill screen.
 * Arguments:
 *   color565: in, uint16_t color565
 * Returns: nothing. */
void panel_fill_screen(uint16_t color565);
/* panel_fill_rect -- Panel fill rect.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 *   color565: in, uint16_t color565
 * Returns: nothing. */
void panel_fill_rect(int x, int y, int w, int h, uint16_t color565);
/* One whole exterior via SRAM gBand (RGB565 host-order src, byte-swapped for
 * QSPI). band_mu is taken only while packing the band -- never held across
 * SPI TX. Pass NULL when the caller serializes access itself.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 *   src: in, const uint16_t *src
 *   stride_px: in, int stride_px
 *   band_mu: in, SemaphoreHandle_t band_mu
 * Returns: nothing. */
void panel_push_exterior(int x, int y, int w, int h, const uint16_t *src,
                         int stride_px, SemaphoreHandle_t band_mu);
/* Same, from pack66 (R6|G6<<8|B6<<16|A2<<24) local pixmaps: Draw's glass
 * path. Honors a2 against a panel-sized underbuffer (0 skip/keep under,
 * 1..2 src-over, 3 replace), then writes resolved RGB565. Clips to the
 * panel. Single caller (the Draw task) -- no band lock.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 *   src: in, const uint32_t *src
 *   stride_px: in, int stride_px
 * Returns: nothing. */
void panel_push_pack66(int x, int y, int w, int h, const uint32_t *src,
                       int stride_px);
/* panel_text -- Panel text.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   s: in, const char *s
 *   scale: in, int scale
 *   color565: in, uint16_t color565
 * Returns: nothing. */
void panel_text(int x, int y, const char *s, int scale, uint16_t color565);
/* Draw glyphs over existing pixels. ink_scale is 0..255 of the glyph alpha.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   s: in, const char *s
 *   scale: in, int scale
 *   color565: in, uint16_t color565
 *   ink_scale: in, int ink_scale
 * Returns: nothing. */
void panel_text_over(int x, int y, const char *s, int scale, uint16_t color565,
                     int ink_scale);
/* Width includes one pixel after every character.
 * Arguments:
 *   s: in, const char *s
 * Returns: int. */
int panel_text_width(const char *s);
/* Ink and paper for the glyph span only. Does not paint the rest of the row.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   s: in, const char *s
 *   scale: in, int scale
 *   ink565: in, uint16_t ink565
 *   paper565: in, uint16_t paper565
 * Returns: nothing. */
void panel_text_on(int x, int y, const char *s, int scale, uint16_t ink565,
                   uint16_t paper565);
