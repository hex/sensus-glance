/* SPDX-License-Identifier: MIT
 * stb_image.h, by Sean Barrett and others, does the work; it is in the public domain. */
#include "jpeg.h"
#include <ihu/ihu.h>

#define STB_IMAGE_IMPLEMENTATION
#define STB_IMAGE_STATIC
#define STBI_ONLY_JPEG
#define STBI_MAX_DIMENSIONS JPEG_SIDE
#define STBI_NO_LINEAR
#define STBI_NO_HDR
#define STBI_NO_STDIO
#define STBI_NO_SIMD                                     /* the kit builds for a processor without NEON */
#define STBI_NO_THREAD_LOCALS
#define STBI_NO_FAILURE_STRINGS
#define STBI_ASSERT(x) do { if (!(x)) __builtin_trap(); } while (0)
#define STBI_MALLOC(n) LocalAlloc(LMEM_FIXED, n)
#define STBI_REALLOC(p, n) ((void *)0)                   /* only its other formats ask for it */
#define STBI_FREE(p) ihu_free(p)
#include "stb/stb_image.h"

int jpeg_read(const unsigned char *from, int bytes, Picture *to)
{
  int colours;
  to->points = stbi_load_from_memory(from, bytes, &to->wide, &to->high, &colours, 3);
  return to->points != 0;
}

void jpeg_free(Picture *p)
{
  stbi_image_free(p->points);
  p->points = 0;
}
