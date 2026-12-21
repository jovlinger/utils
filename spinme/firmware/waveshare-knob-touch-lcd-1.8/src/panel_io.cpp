#include "panel_io.h"

#include <string.h>

#include <driver/gpio.h>
#include <driver/spi_master.h>
#include <esp_heap_caps.h>
#include <esp_log.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

#include "board_pins.h"
#include "glyph_file.h"
#include "layout_box.h"

static const int kClockHz = 40 * 1000 * 1000;
static const int kBandRows = 16;

static const char *kTag = "panel";
static spi_device_handle_t gDev = nullptr;
static bool gTxLogged = false;
alignas(4) static uint16_t gBand[LCD_WIDTH * kBandRows];
/* Host-order RGB565. gFront matches the glass. Draws write gBack. */
static uint16_t *gFront = nullptr;
static uint16_t *gBack = nullptr;
static bool gGlassSynced = false;

/* swap16 -- Swap16.
 * Arguments:
 *   color: in, uint16_t color
 * Returns: uint16_t. */
static uint16_t swap16(uint16_t color) {
  return (uint16_t)((color << 8) | (color >> 8));
}

/* tx -- Tx.
 * Arguments:
 *   bytes: in, const uint8_t *bytes
 *   len: in, size_t len
 *   flags: in, uint32_t flags
 * Returns: nothing. */
static void tx(const uint8_t *bytes, size_t len, uint32_t flags) {
  spi_transaction_t trans;
  memset(&trans, 0, sizeof(trans));
  trans.length = len * 8;
  trans.tx_buffer = bytes;
  trans.flags = flags;
  const esp_err_t err = spi_device_polling_transmit(gDev, &trans);
  if (err != ESP_OK && !gTxLogged) {
    gTxLogged = true;
    ESP_LOGE(kTag, "spi tx %d flags %u len %u", (int)err, (unsigned)flags,
             (unsigned)len);
  }
}

/* Waveshare esp_lcd path: 32-bit command word in 1-bit mode, pixel bytes in 4-bit mode.
 * The word is sent as a buffer, wire order 0xOP, 0x00, reg, 0x00.

 * Arguments:
 *   opcode: in, uint8_t opcode
 *   reg: in, uint8_t reg
 *   data: in, const uint8_t *data
 *   len: in, size_t len
 *   data_quad: in, bool data_quad
 * Returns: nothing. */
static void tx_word(uint8_t opcode, uint8_t reg, const uint8_t *data, size_t len,
                    bool data_quad) {
  uint8_t word[4] = {opcode, 0x00, reg, 0x00};
  uint8_t scratch[16];
  const uint8_t *payload = data;
  if (data != nullptr && len > 0) {
    if (len > sizeof(scratch)) {
      len = sizeof(scratch);
    }
    memcpy(scratch, data, len);
    payload = scratch;
    tx(word, 4, SPI_TRANS_CS_KEEP_ACTIVE);
    tx(payload, len, data_quad ? SPI_TRANS_MODE_QIO : 0);
  } else {
    tx(word, 4, 0);
  }
}

/* panel_cmd -- Panel cmd.
 * Arguments:
 *   cmd: in, uint8_t cmd
 *   data: in, const uint8_t *data
 *   len: in, size_t len
 * Returns: nothing. */
void panel_cmd(uint8_t cmd, const uint8_t *data, size_t len) {
  tx_word(0x02, cmd, data, len, false);
}

/* set_window -- Set window.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 * Returns: nothing. */
static void set_window(int x, int y, int w, int h) {
  const int x1 = x + w - 1;
  const int y1 = y + h - 1;
  const uint8_t caset[4] = {
      (uint8_t)((x >> 8) & 0xff),
      (uint8_t)(x & 0xff),
      (uint8_t)((x1 >> 8) & 0xff),
      (uint8_t)(x1 & 0xff),
  };
  const uint8_t raset[4] = {
      (uint8_t)((y >> 8) & 0xff),
      (uint8_t)(y & 0xff),
      (uint8_t)((y1 >> 8) & 0xff),
      (uint8_t)(y1 & 0xff),
  };
  panel_cmd(0x2A, caset, 4);
  panel_cmd(0x2B, raset, 4);
}

/* write_pixels -- Write pixels.
 * Arguments:
 *   pixels: in, const uint16_t *pixels
 *   count: in, size_t count
 * Returns: nothing. */
static void write_pixels(const uint16_t *pixels, size_t count);

/* rgba_to_565 -- Rgba to 565.
 * Arguments:
 *   px: in, const uint8_t *px
 * Returns: uint16_t. */
static uint16_t rgba_to_565(const uint8_t *px) {
  const uint16_t r = (uint16_t)(px[0] >> 3);
  const uint16_t g = (uint16_t)(px[1] >> 2);
  const uint16_t b = (uint16_t)(px[2] >> 3);
  return (uint16_t)((r << 11) | (g << 5) | b);
}

/* panel_push_rgba_span -- Panel push rgba span.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   row: in, const uint8_t *row
 * Returns: nothing. */
void panel_push_rgba_span(int x, int y, int w, const uint8_t *row) {
  if (gDev == nullptr || row == nullptr || w <= 0 || y < 0 || y >= LCD_HEIGHT) {
    return;
  }
  if (x < 0) {
    row += (size_t)(-x) * 4u;
    w += x;
    x = 0;
  }
  if (x >= LCD_WIDTH || w <= 0) {
    return;
  }
  if (x + w > LCD_WIDTH) {
    w = LCD_WIDTH - x;
  }
  for (int i = 0; i < w; ++i) {
    gBand[i] = swap16(rgba_to_565(row + (size_t)i * 4u));
  }
  set_window(x, y, w, 1);
  write_pixels(gBand, (size_t)w);
}

/* write_pixels -- Write pixels.
 * Arguments:
 *   pixels: in, const uint16_t *pixels
 *   count: in, size_t count
 * Returns: nothing. */
static void write_pixels(const uint16_t *pixels, size_t count) {
  uint8_t word[4] = {0x32, 0x00, 0x2C, 0x00};
  const uint8_t *cursor = (const uint8_t *)pixels;
  size_t bytes = count * 2;
  tx(word, 4, SPI_TRANS_CS_KEEP_ACTIVE);
  while (bytes > 0) {
    size_t chunk = bytes;
    if (chunk > LCD_WIDTH * kBandRows * 2) {
      chunk = LCD_WIDTH * kBandRows * 2;
    }
    const uint32_t keep = (chunk < bytes) ? SPI_TRANS_CS_KEEP_ACTIVE : 0;
    tx(cursor, chunk, SPI_TRANS_MODE_QIO | keep);
    cursor += chunk;
    bytes -= chunk;
  }
}

/* panel_begin -- Panel begin.
 * Arguments: none.
 * Returns: bool. */
bool panel_begin(void) {
  spi_bus_config_t buscfg;
  memset(&buscfg, 0, sizeof(buscfg));
  buscfg.mosi_io_num = PIN_LCD_DATA0;
  buscfg.miso_io_num = PIN_LCD_DATA1;
  buscfg.sclk_io_num = PIN_LCD_PCLK;
  buscfg.quadwp_io_num = PIN_LCD_DATA2;
  buscfg.quadhd_io_num = PIN_LCD_DATA3;
  buscfg.max_transfer_sz = LCD_WIDTH * kBandRows * 2 + 8;
  if (spi_bus_initialize(SPI2_HOST, &buscfg, SPI_DMA_CH_AUTO) != ESP_OK) {
    return false;
  }
  spi_device_interface_config_t devcfg;
  memset(&devcfg, 0, sizeof(devcfg));
  devcfg.flags = SPI_DEVICE_HALFDUPLEX;
  devcfg.clock_speed_hz = kClockHz;
  devcfg.mode = 0;
  devcfg.spics_io_num = PIN_LCD_CS;
  devcfg.queue_size = 1;
  if (spi_bus_add_device(SPI2_HOST, &devcfg, &gDev) != ESP_OK) {
    return false;
  }
  /* CS must stay asserted across the command word and the following data.
   * That flag is rejected unless this device already owns the bus. */
  if (spi_device_acquire_bus(gDev, portMAX_DELAY) != ESP_OK) {
    return false;
  }
  glyph_file_mmap();
  return true;
}

/* panel_buffers_begin -- Panel buffers begin.
 * Arguments: none.
 * Returns: bool. */
bool panel_buffers_begin(void) {
  const size_t bytes = (size_t)LCD_WIDTH * (size_t)LCD_HEIGHT * sizeof(uint16_t);
  gFront = static_cast<uint16_t *>(
      heap_caps_malloc(bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  gBack = static_cast<uint16_t *>(
      heap_caps_malloc(bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  if (gFront == nullptr || gBack == nullptr) {
    heap_caps_free(gFront);
    heap_caps_free(gBack);
    gFront = nullptr;
    gBack = nullptr;
    ESP_LOGE(kTag, "framebuffer alloc failed");
    return false;
  }
  memset(gFront, 0, bytes);
  memset(gBack, 0, bytes);
  gGlassSynced = false;
  ESP_LOGI(kTag, "double buffer %u bytes x2", (unsigned)bytes);
  return true;
}

/* buf_fill_rect -- Buf fill rect.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 *   color565: in, uint16_t color565
 * Returns: nothing. */
static void buf_fill_rect(int x, int y, int w, int h, uint16_t color565) {
  for (int row = 0; row < h; ++row) {
    uint16_t *dst = gBack + (size_t)(y + row) * LCD_WIDTH + x;
    for (int col = 0; col < w; ++col) {
      dst[col] = color565;
    }
  }
}

/* blend255 -- Blend255.
 * Arguments:
 *   dst: in, uint16_t dst
 *   src: in, uint16_t src
 *   alpha: in, int alpha
 * Returns: uint16_t. */
static uint16_t blend255(uint16_t dst, uint16_t src, int alpha) {
  if (alpha <= 0) {
    return dst;
  }
  if (alpha >= 255) {
    return src;
  }
  const int inv = 255 - alpha;
  const int dr = (dst >> 11) & 31;
  const int dg = (dst >> 5) & 63;
  const int db = dst & 31;
  const int sr = (src >> 11) & 31;
  const int sg = (src >> 5) & 63;
  const int sb = src & 31;
  const int r = (sr * alpha + dr * inv) / 255;
  const int g = (sg * alpha + dg * inv) / 255;
  const int b = (sb * alpha + db * inv) / 255;
  return static_cast<uint16_t>((r << 11) | (g << 5) | b);
}

/* panel_text_width -- Panel text width.
 * Arguments:
 *   s: in, const char *s
 * Returns: int. */
int panel_text_width(const char *s) {
  int width = 0;
  int height = 0;
  glyph_line_size(s, &width, &height);
  return width;
}

static const int kTextCap = 96;

/* Alpha from the mapped glyph. RGB in the file is white; the caller tints.
 * Arguments:
 *   base: inout, uint16_t *base
 *   stride: in, int stride
 *   origin_x: in, int origin_x
 *   origin_y: in, int origin_y
 *   glyph_w: in, int glyph_w
 *   glyph_h: in, int glyph_h
 *   rgba: in, const uint8_t *rgba
 *   clip_x: in, int clip_x
 *   clip_y: in, int clip_y
 *   clip_w: in, int clip_w
 *   clip_h: in, int clip_h
 *   ink565: in, uint16_t ink565
 *   ink_scale: in, int ink_scale
 * Returns: nothing. */
static void paint_rgba(uint16_t *base, int stride, int origin_x, int origin_y,
                       int glyph_w, int glyph_h, const uint8_t *rgba,
                       int clip_x, int clip_y, int clip_w, int clip_h,
                       uint16_t ink565, int ink_scale) {
  const int clip_r = clip_x + clip_w;
  const int clip_b = clip_y + clip_h;
  for (int row = 0; row < glyph_h; ++row) {
    const int py = origin_y + row;
    for (int col = 0; col < glyph_w; ++col) {
      const int px = origin_x + col;
      int alpha = rgba[(size_t)(row * glyph_w + col) * 4 + 3];
      alpha = alpha * ink_scale / 255;
      if (alpha == 0 || px < clip_x || px >= clip_r || py < clip_y ||
          py >= clip_b) {
        continue;
      }
      uint16_t *dst = base + static_cast<size_t>(py) * stride + px;
      *dst = blend255(*dst, ink565, alpha);
    }
  }
}

/* layout_text -- Layout text.
 * Arguments:
 *   s: in, const char *s
 *   boxes: inout, LayBox *boxes
 *   rgba: in, const uint8_t **rgba
 *   placed: inout, LayAt *placed
 *   line: inout, LayUnion *line
 * Returns: int. */
static int layout_text(const char *s, LayBox *boxes, const uint8_t **rgba,
                       LayAt *placed, LayUnion *line) {
  const int n = glyph_line_items(s, boxes, rgba, kTextCap);
  if (n <= 0) {
    return 0;
  }
  lay_l2r(boxes, n, VAlign_bot, placed, line);
  return n;
}

/* panel_push_exterior -- Panel push exterior.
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
                         int stride_px, SemaphoreHandle_t band_mu) {
  int row = 0;
  if (gDev == nullptr || src == nullptr || w <= 0 || h <= 0 || stride_px < w) {
    return;
  }
  if (x < 0 || y < 0 || x + w > LCD_WIDTH || y + h > LCD_HEIGHT) {
    return;
  }
  while (row < h) {
    int rows = h - row;
    int max_rows = (LCD_WIDTH * kBandRows) / w;
    int n = 0;
    if (max_rows < 1) {
      max_rows = 1;
    }
    if (rows > max_rows) {
      rows = max_rows;
    }
    /* Pack band under optional lock; release before SPI TX. */
    if (band_mu != nullptr) {
      xSemaphoreTake(band_mu, portMAX_DELAY);
    }
    for (int r = 0; r < rows; ++r) {
      const uint16_t *line = src + (size_t)(row + r) * (size_t)stride_px;
      for (int c = 0; c < w; ++c) {
        gBand[n++] = swap16(line[c]);
      }
    }
    if (band_mu != nullptr) {
      xSemaphoreGive(band_mu);
    }
    set_window(x, y + row, w, rows);
    write_pixels(gBand, (size_t)n);
    row += rows;
  }
}

/* pack66_to_565 -- Pack66 to 565.
 * Arguments:
 *   px: in, uint32_t px
 * Returns: uint16_t. */
static inline uint16_t pack66_to_565(uint32_t px) {
  const uint16_t r6 = (uint16_t)(px & 0x3f);
  const uint16_t g6 = (uint16_t)((px >> 8) & 0x3f);
  const uint16_t b6 = (uint16_t)((px >> 16) & 0x3f);
  return (uint16_t)(((r6 >> 1) << 11) | (g6 << 5) | (b6 >> 1));
}

/* pack66_a2 -- Pack66 a2.
 * Arguments:
 *   px: in, uint32_t px
 * Returns: uint8_t. */
static inline uint8_t pack66_a2(uint32_t px) {
  return (uint8_t)((px >> 24) & 3u);
}

/* a2 src-over in RGB565: a=0 keep dst, a=3 src, else (s*a + d*(3-a))/3.
 * Arguments:
 *   dst: in, uint16_t dst
 *   src: in, uint16_t src
 *   a2: in, uint8_t a2
 * Returns: uint16_t. */
static uint16_t blend_a2_565(uint16_t dst, uint16_t src, uint8_t a2) {
  if (a2 == 0) {
    return dst;
  }
  if (a2 >= 3) {
    return src;
  }
  const int sa = (int)a2;
  const int inv = 3 - sa;
  const int dr = (dst >> 11) & 31;
  const int dg = (dst >> 5) & 63;
  const int db = dst & 31;
  const int sr = (src >> 11) & 31;
  const int sg = (src >> 5) & 63;
  const int sb = src & 31;
  const int r = (sr * sa + dr * inv) / 3;
  const int g = (sg * sa + dg * inv) / 3;
  const int b = (sb * sa + db * inv) / 3;
  return static_cast<uint16_t>((r << 11) | (g << 5) | b);
}

/* Shadow of what pack66 has put on the glass; a2 blends against this. */
static uint16_t *gPackUnder = nullptr;

/* ensure_pack_under -- Ensure pack under.
 * Arguments: none.
 * Returns: bool. */
static bool ensure_pack_under(void) {
  if (gPackUnder != nullptr) {
    return true;
  }
  const size_t bytes =
      (size_t)LCD_WIDTH * (size_t)LCD_HEIGHT * sizeof(uint16_t);
  gPackUnder = static_cast<uint16_t *>(
      heap_caps_malloc(bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  if (gPackUnder == nullptr) {
    gPackUnder = static_cast<uint16_t *>(malloc(bytes));
  }
  if (gPackUnder == nullptr) {
    return false;
  }
  memset(gPackUnder, 0, bytes);
  return true;
}

/* panel_push_pack66 -- Panel push pack66.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 *   src: in, const uint32_t *src
 *   stride_px: in, int stride_px
 * Returns: nothing. */
void panel_push_pack66(int x, int y, int w, int h, const uint32_t *src,
                       int stride_px) {
  int row = 0;
  int sx0 = 0;
  int sy0 = 0;
  if (gDev == nullptr || src == nullptr || w <= 0 || h <= 0 || stride_px < w) {
    return;
  }
  if (!ensure_pack_under()) {
    return;
  }
  if (x < 0) {
    sx0 = -x;
    w += x;
    x = 0;
  }
  if (y < 0) {
    sy0 = -y;
    h += y;
    y = 0;
  }
  if (x >= LCD_WIDTH || y >= LCD_HEIGHT || w <= 0 || h <= 0) {
    return;
  }
  if (x + w > LCD_WIDTH) {
    w = LCD_WIDTH - x;
  }
  if (y + h > LCD_HEIGHT) {
    h = LCD_HEIGHT - y;
  }
  while (row < h) {
    int rows = h - row;
    int max_rows = (LCD_WIDTH * kBandRows) / w;
    int n = 0;
    if (max_rows < 1) {
      max_rows = 1;
    }
    if (rows > max_rows) {
      rows = max_rows;
    }
    for (int r = 0; r < rows; ++r) {
      const uint32_t *line =
          src + (size_t)(sy0 + row + r) * (size_t)stride_px + (size_t)sx0;
      uint16_t *under =
          gPackUnder + (size_t)(y + row + r) * (size_t)LCD_WIDTH + (size_t)x;
      for (int c = 0; c < w; ++c) {
        const uint32_t px = line[c];
        const uint8_t a2 = pack66_a2(px);
        uint16_t out;
        if (a2 == 0) {
          out = under[c]; /* keep album art / prior chrome */
        } else {
          out = blend_a2_565(under[c], pack66_to_565(px), a2);
          under[c] = out;
        }
        gBand[n++] = swap16(out);
      }
    }
    set_window(x, y + row, w, rows);
    write_pixels(gBand, (size_t)n);
    row += rows;
  }
}

/* push_rect -- Push rect.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 * Returns: nothing. */
static void push_rect(int x, int y, int w, int h) {
  if (gBack == nullptr) {
    return;
  }
  panel_push_exterior(x, y, w, h, gBack + (size_t)y * LCD_WIDTH + x, LCD_WIDTH,
                      nullptr);
}

/* row_dirty_span -- Row dirty span.
 * Arguments:
 *   y: in, int y
 *   x0: inout, int *x0
 *   x1: inout, int *x1
 * Returns: bool. */
static bool row_dirty_span(int y, int *x0, int *x1) {
  const uint16_t *back = gBack + (size_t)y * LCD_WIDTH;
  const uint16_t *front = gFront + (size_t)y * LCD_WIDTH;
  int left = -1;
  int right = -1;
  for (int x = 0; x < LCD_WIDTH; ++x) {
    if (back[x] != front[x]) {
      if (left < 0) {
        left = x;
      }
      right = x;
    }
  }
  if (left < 0) {
    return false;
  }
  *x0 = left;
  *x1 = right;
  return true;
}

/* Draw has already filled gBack. Push spans that differ, then make that
 * frame the one we compare against next time.
 * Arguments: none.
 * Returns: nothing. */
void panel_present(void) {
  if (gFront == nullptr || gBack == nullptr) {
    return;
  }
  if (!gGlassSynced) {
    push_rect(0, 0, LCD_WIDTH, LCD_HEIGHT);
    gGlassSynced = true;
  } else {
    int y = 0;
    while (y < LCD_HEIGHT) {
      int x0 = 0;
      int x1 = 0;
      if (!row_dirty_span(y, &x0, &x1)) {
        y++;
        continue;
      }
      const int y0 = y;
      int ux0 = x0;
      int ux1 = x1;
      y++;
      while (y < LCD_HEIGHT && (y - y0) < kBandRows) {
        int nx0 = 0;
        int nx1 = 0;
        if (!row_dirty_span(y, &nx0, &nx1)) {
          break;
        }
        if (nx0 < ux0) {
          ux0 = nx0;
        }
        if (nx1 > ux1) {
          ux1 = nx1;
        }
        y++;
      }
      push_rect(ux0, y0, ux1 - ux0 + 1, y - y0);
    }
  }
  uint16_t *held = gFront;
  gFront = gBack;
  gBack = held;
}

/* panel_fill_screen -- Panel fill screen.
 * Arguments:
 *   color565: in, uint16_t color565
 * Returns: nothing. */
void panel_fill_screen(uint16_t color565) {
  if (gBack != nullptr) {
    buf_fill_rect(0, 0, LCD_WIDTH, LCD_HEIGHT, color565);
    return;
  }
  const uint16_t swapped = swap16(color565);
  for (int i = 0; i < LCD_WIDTH * kBandRows; ++i) {
    gBand[i] = swapped;
  }
  set_window(0, 0, LCD_WIDTH, LCD_HEIGHT);
  uint8_t word[4] = {0x32, 0x00, 0x2C, 0x00};
  tx(word, 4, SPI_TRANS_CS_KEEP_ACTIVE);
  const size_t band_bytes = LCD_WIDTH * kBandRows * 2;
  size_t left = (size_t)LCD_WIDTH * LCD_HEIGHT * 2;
  while (left > 0) {
    size_t chunk = left < band_bytes ? left : band_bytes;
    const uint32_t keep = (chunk < left) ? SPI_TRANS_CS_KEEP_ACTIVE : 0;
    tx((const uint8_t *)gBand, chunk, SPI_TRANS_MODE_QIO | keep);
    left -= chunk;
  }
}

/* panel_fill_rect -- Panel fill rect.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   w: in, int w
 *   h: in, int h
 *   color565: in, uint16_t color565
 * Returns: nothing. */
void panel_fill_rect(int x, int y, int w, int h, uint16_t color565) {
  if (w <= 0 || h <= 0) {
    return;
  }
  if (x < 0) {
    w += x;
    x = 0;
  }
  if (y < 0) {
    h += y;
    y = 0;
  }
  if (x >= LCD_WIDTH || y >= LCD_HEIGHT || w <= 0 || h <= 0) {
    return;
  }
  if (x + w > LCD_WIDTH) {
    w = LCD_WIDTH - x;
  }
  if (y + h > LCD_HEIGHT) {
    h = LCD_HEIGHT - y;
  }
  if (gBack != nullptr) {
    buf_fill_rect(x, y, w, h, color565);
    return;
  }
  const uint16_t swapped = swap16(color565);
  int row = 0;
  while (row < h) {
    int rows = h - row;
    if (rows > kBandRows) {
      rows = kBandRows;
    }
    for (int i = 0; i < w * rows; ++i) {
      gBand[i] = swapped;
    }
    set_window(x, y + row, w, rows);
    write_pixels(gBand, (size_t)w * (size_t)rows);
    row += rows;
  }
}

/* paint_line -- Paint line.
 * Arguments:
 *   base: inout, uint16_t *base
 *   stride: in, int stride
 *   origin_x: in, int origin_x
 *   origin_y: in, int origin_y
 *   local_x: in, int local_x
 *   local_y: in, int local_y
 *   boxes: in, const LayBox *boxes
 *   rgba: in, const uint8_t **rgba
 *   placed: in, const LayAt *placed
 *   n: in, int n
 *   clip_x: in, int clip_x
 *   clip_y: in, int clip_y
 *   clip_w: in, int clip_w
 *   clip_h: in, int clip_h
 *   ink565: in, uint16_t ink565
 *   ink_scale: in, int ink_scale
 * Returns: nothing. */
static void paint_line(uint16_t *base, int stride, int origin_x, int origin_y,
                       int local_x, int local_y, const LayBox *boxes,
                       const uint8_t **rgba, const LayAt *placed, int n,
                       int clip_x, int clip_y, int clip_w, int clip_h,
                       uint16_t ink565, int ink_scale) {
  for (int i = 0; i < n; ++i) {
    if (rgba[i] == nullptr) {
      continue;
    }
    paint_rgba(base, stride, origin_x + lay_left(&placed[i]) - local_x,
               origin_y + lay_top(&placed[i]) - local_y, boxes[i].w, boxes[i].h,
               rgba[i], clip_x, clip_y, clip_w, clip_h, ink565, ink_scale);
  }
}

/* panel_text -- Panel text.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   s: in, const char *s
 *   scale: in, int scale
 *   color565: in, uint16_t color565
 * Returns: nothing. */
void panel_text(int x, int y, const char *s, int scale, uint16_t color565) {
  (void)scale;
  if (s == nullptr || s[0] == '\0') {
    return;
  }
  LayBox boxes[kTextCap];
  const uint8_t *rgba[kTextCap];
  LayAt placed[kTextCap];
  LayUnion line;
  const int n = layout_text(s, boxes, rgba, placed, &line);
  const int row_h = line.h;
  if (n <= 0 || row_h <= 0 || y < 0 || y + row_h > LCD_HEIGHT) {
    return;
  }
  if (gBack != nullptr) {
    buf_fill_rect(0, y, LCD_WIDTH, row_h, 0x0000);
    paint_line(gBack, LCD_WIDTH, x, y, line.x, line.y, boxes, rgba, placed, n, 0,
               y, LCD_WIDTH, row_h, color565, 255);
    return;
  }
  if (row_h > kBandRows) {
    return;
  }
  for (int i = 0; i < LCD_WIDTH * row_h; ++i) {
    gBand[i] = 0x0000;
  }
  paint_line(gBand, LCD_WIDTH, x, 0, line.x, line.y, boxes, rgba, placed, n, 0, 0,
             LCD_WIDTH, row_h, color565, 255);
  for (int i = 0; i < LCD_WIDTH * row_h; ++i) {
    gBand[i] = swap16(gBand[i]);
  }
  set_window(0, y, LCD_WIDTH, row_h);
  write_pixels(gBand, (size_t)LCD_WIDTH * row_h);
}

/* panel_text_on -- Panel text on.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   s: in, const char *s
 *   scale: in, int scale
 *   ink565: in, uint16_t ink565
 *   paper565: in, uint16_t paper565
 * Returns: nothing. */
void panel_text_on(int x, int y, const char *s, int scale, uint16_t ink565,
                   uint16_t paper565) {
  (void)scale;
  if (s == nullptr || s[0] == '\0') {
    return;
  }
  LayBox boxes[kTextCap];
  const uint8_t *rgba[kTextCap];
  LayAt placed[kTextCap];
  LayUnion line;
  const int n = layout_text(s, boxes, rgba, placed, &line);
  const int row_w = line.w;
  const int row_h = line.h;
  if (n <= 0 || row_w <= 0 || row_h <= 0 || row_h > LCD_HEIGHT) {
    return;
  }
  if (x < 0 || y < 0 || x + row_w > LCD_WIDTH || y + row_h > LCD_HEIGHT) {
    return;
  }
  if (gBack != nullptr) {
    buf_fill_rect(x, y, row_w, row_h, paper565);
    paint_line(gBack, LCD_WIDTH, x, y, line.x, line.y, boxes, rgba, placed, n, x, y,
               row_w, row_h, ink565, 255);
    return;
  }
  if (row_h > kBandRows) {
    return;
  }
  for (int i = 0; i < row_w * row_h; ++i) {
    gBand[i] = paper565;
  }
  paint_line(gBand, row_w, 0, 0, line.x, line.y, boxes, rgba, placed, n, 0, 0,
             row_w, row_h, ink565, 255);
  for (int i = 0; i < row_w * row_h; ++i) {
    gBand[i] = swap16(gBand[i]);
  }
  set_window(x, y, row_w, row_h);
  write_pixels(gBand, (size_t)row_w * row_h);
}

/* panel_text_over -- Panel text over.
 * Arguments:
 *   x: in, int x
 *   y: in, int y
 *   s: in, const char *s
 *   scale: in, int scale
 *   color565: in, uint16_t color565
 *   ink_scale: in, int ink_scale
 * Returns: nothing. */
void panel_text_over(int x, int y, const char *s, int scale, uint16_t color565,
                     int ink_scale) {
  (void)scale;
  if (s == nullptr || s[0] == '\0' || gBack == nullptr) {
    return;
  }
  if (ink_scale < 0) {
    ink_scale = 0;
  }
  if (ink_scale > 255) {
    ink_scale = 255;
  }
  LayBox boxes[kTextCap];
  const uint8_t *rgba[kTextCap];
  LayAt placed[kTextCap];
  LayUnion line;
  const int n = layout_text(s, boxes, rgba, placed, &line);
  const int row_h = line.h;
  if (n <= 0 || row_h <= 0 || y < 0 || y + row_h > LCD_HEIGHT) {
    return;
  }
  paint_line(gBack, LCD_WIDTH, x, y, line.x, line.y, boxes, rgba, placed, n, 0, y,
             LCD_WIDTH, row_h, color565, ink_scale);
}
