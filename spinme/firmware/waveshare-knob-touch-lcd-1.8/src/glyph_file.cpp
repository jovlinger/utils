#include "glyph_file.h"

#include <esp_log.h>

static const char *kTag = "glyphs";
static const uint32_t kMagic = 0x31594C47u;
static const int kItemCap = 96;

extern const uint8_t glyphs_bin_start[] asm("glyphs_bin_start");
extern const uint8_t glyphs_bin_end[] asm("glyphs_bin_end");

/* The app image is already mapped through the flash cache. glyphs.bin is
 * linked into .rodata, so this pointer is that mapping. */
static const uint8_t *gMap = nullptr;
static size_t gMapLen = 0;

/* rd32 -- Rd32.
 * Arguments:
 *   p: in, const uint8_t *p
 * Returns: uint32_t. */
static uint32_t rd32(const uint8_t *p) {
  return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
         ((uint32_t)p[3] << 24);
}

/* rd_i16 -- Rd i16.
 * Arguments:
 *   p: in, const uint8_t *p
 * Returns: int. */
static int rd_i16(const uint8_t *p) {
  int v = (int)p[0] | ((int)p[1] << 8);
  if (v & 0x8000) {
    v -= 0x10000;
  }
  return v;
}

/* rd_u16 -- Rd u16.
 * Arguments:
 *   p: in, const uint8_t *p
 * Returns: int. */
static int rd_u16(const uint8_t *p) {
  return (int)p[0] | ((int)p[1] << 8);
}

/* glyph_file_mmap -- Glyph file mmap.
 * Arguments: none.
 * Returns: bool. */
bool glyph_file_mmap(void) {
  if (gMap != nullptr) {
    return true;
  }
  const uintptr_t start = reinterpret_cast<uintptr_t>(glyphs_bin_start);
  const uintptr_t end = reinterpret_cast<uintptr_t>(glyphs_bin_end);
  if (end < start + 40) {
    ESP_LOGE(kTag, "glyph file is too small");
    return false;
  }
  if (rd32(glyphs_bin_start) != kMagic) {
    ESP_LOGE(kTag, "glyph file magic mismatch");
    return false;
  }
  gMap = glyphs_bin_start;
  gMapLen = (size_t)(end - start);
  ESP_LOGI(kTag, "mapped %u bytes", (unsigned)gMapLen);
  return true;
}

/* ready -- Ready.
 * Arguments: none.
 * Returns: bool. */
static bool ready(void) {
  if (gMap != nullptr) {
    return true;
  }
  return glyph_file_mmap();
}

/* field -- Field.
 * Arguments:
 *   index: in, int index
 * Returns: uint32_t. */
static uint32_t field(int index) {
  if (!ready()) {
    return 0;
  }
  return rd32(gMap + (size_t)index * 4);
}

/* glyph_body_h -- Glyph body h.
 * Arguments: none.
 * Returns: int. */
int glyph_body_h(void) { return (int)field(3); }

/* glyph_letter_hshim -- Glyph letter hshim.
 * Arguments: none.
 * Returns: LayBox. */
LayBox glyph_letter_hshim(void) { return lay_hshim((int)field(4)); }

/* glyph_word_hshim -- Glyph word hshim.
 * Arguments: none.
 * Returns: LayBox. */
LayBox glyph_word_hshim(void) { return lay_hshim((int)field(5)); }

/* glyph_line_vshim -- Glyph line vshim.
 * Arguments: none.
 * Returns: LayBox. */
LayBox glyph_line_vshim(void) { return lay_vshim((int)field(6)); }

/* glyph_section_vshim -- Glyph section vshim.
 * Arguments: none.
 * Returns: LayBox. */
LayBox glyph_section_vshim(void) { return lay_vshim((int)field(7)); }

/* find_rec -- Find rec.
 * Arguments:
 *   key: in, uint32_t key
 * Returns: const uint8_t *. */
static const uint8_t *find_rec(uint32_t key) {
  if (!ready()) {
    return nullptr;
  }
  const uint32_t count = field(2);
  const uint32_t index_off = field(8);
  for (uint32_t i = 0; i < count; ++i) {
    const uint8_t *ent = gMap + index_off + (size_t)i * 8;
    if (ent + 8 > gMap + gMapLen) {
      return nullptr;
    }
    if (rd32(ent) == key) {
      const uint32_t off = rd32(ent + 4);
      if (off + 12 > gMapLen) {
        return nullptr;
      }
      return gMap + off;
    }
  }
  return nullptr;
}

/* find_glyph -- Find glyph.
 * Arguments:
 *   code: in, unsigned char code
 *   w: inout, int *w
 *   h: inout, int *h
 *   rgba: in, const uint8_t **rgba
 * Returns: const uint8_t *. */
static const uint8_t *find_glyph(unsigned char code, int *w, int *h,
                                 const uint8_t **rgba) {
  const uint8_t *rec = find_rec(code);
  if (rec == nullptr && code != '?') {
    rec = find_rec('?');
  }
  if (rec == nullptr) {
    return nullptr;
  }
  *w = rd_u16(rec + 8);
  *h = rd_u16(rec + 10);
  *rgba = rec + 12;
  return rec;
}

/* glyph_line_items -- Glyph line items.
 * Arguments:
 *   s: in, const char *s
 *   boxes: inout, LayBox *boxes
 *   rgba: in, const uint8_t **rgba
 *   cap: in, int cap
 * Returns: int. */
int glyph_line_items(const char *s, LayBox *boxes, const uint8_t **rgba, int cap) {
  if (s == nullptr || boxes == nullptr || rgba == nullptr || cap <= 0) {
    return 0;
  }
  int n = 0;
  bool prev = false;
  for (const char *p = s; *p != '\0' && n < cap; ++p) {
    if (*p == ' ') {
      boxes[n] = glyph_word_hshim();
      rgba[n] = nullptr;
      n++;
      prev = false;
      continue;
    }
    if (prev && n < cap) {
      boxes[n] = glyph_letter_hshim();
      rgba[n] = nullptr;
      n++;
    }
    if (n >= cap) {
      break;
    }
    int w = 0;
    int h = 0;
    const uint8_t *pixels = nullptr;
    if (find_glyph(static_cast<unsigned char>(*p), &w, &h, &pixels) == nullptr) {
      prev = false;
      continue;
    }
    boxes[n].w = w;
    boxes[n].h = h;
    rgba[n] = pixels;
    n++;
    prev = true;
  }
  return n;
}

/* glyph_line_size -- Glyph line size.
 * Arguments:
 *   s: in, const char *s
 *   w: inout, int *w
 *   h: inout, int *h
 * Returns: int. */
int glyph_line_size(const char *s, int *w, int *h) {
  LayBox boxes[kItemCap];
  const uint8_t *rgba[kItemCap];
  const int n = glyph_line_items(s, boxes, rgba, kItemCap);
  bool any = false;
  for (int i = 0; i < n; ++i) {
    if (rgba[i] != nullptr) {
      any = true;
      break;
    }
  }
  if (!any) {
    if (w != nullptr) {
      *w = 0;
    }
    if (h != nullptr) {
      *h = 0;
    }
    return 0;
  }
  LayAt placed[kItemCap];
  LayUnion line;
  lay_l2r(boxes, n, VAlign_bot, placed, &line);
  if (w != nullptr) {
    *w = line.w;
  }
  if (h != nullptr) {
    *h = line.h;
  }
  return 1;
}
