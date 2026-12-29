/* SPDX-License-Identifier: MIT
 * A JPEG picture to its points. The unit's Qt most likely reads no JPEG. Any thread. */
#pragma once
enum { JPEG_SIDE = 2048 };                               /* points; a larger picture is refused before any memory is taken for it */
typedef struct { int wide, high; unsigned char *points; } Picture;      /* red, green and blue of each, from the top left, no gap between the rows */

int jpeg_read(const unsigned char *from, int bytes, Picture *to);       /* 0: it is no JPEG, too large or broken, or the memory is not there */
void jpeg_free(Picture *p);
