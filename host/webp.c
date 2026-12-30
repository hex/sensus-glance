/* SPDX-License-Identifier: MIT
 * libwebp, by Google, does the work: third_party/libwebp. */
#include "webp.h"
#include <ihu/ihu.h>
#include "webp/decode.h"

/* What libwebp asks of a C library. The points come from here too, so ihu_free fits them */
void *malloc(size_t bytes) { return LocalAlloc(LMEM_FIXED, bytes); }
void *calloc(size_t many, size_t bytes) { return LocalAlloc(LMEM_ZEROINIT, many * bytes); }      /* libwebp has looked whether that is too much */
void free(void *p) { ihu_free(p); }

int webp_read(const unsigned char *from, unsigned bytes, Size wanted, Decoded *to)
{
  WebPDecoderConfig c;
  if (!WebPInitDecoderConfig(&c)) return VP8_STATUS_INVALID_PARAM;
  int status = WebPGetFeatures(from, bytes, &c.input);
  if (status) return status;
  c.output.colorspace = c.input.has_alpha ? MODE_bgrA : MODE_BGRA;
  c.options.use_scaling = wanted.wide != c.input.width || wanted.high != c.input.height;
  c.options.scaled_width = wanted.wide;
  c.options.scaled_height = wanted.high;
  status = WebPDecode(from, bytes, &c);
  if (status) WebPFreeDecBuffer(&c.output);
  else *to = (Decoded){ c.input.has_alpha, c.output.u.RGBA.rgba };
  return status;
}
