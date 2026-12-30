/* SPDX-License-Identifier: MIT
 * A WebP picture to its points. From any thread, but one picture at a time: libwebp sets itself up without a lock. */
#pragma once
typedef struct { int wide, high; } Size;                 /* points; laid out as Qt's QSize */

/* Blue, green, red and alpha of each point, from the top left, no gap between the rows. clear: the picture has an alpha, and the colours are multiplied
 * by it; else the alpha is 255. ihu_free frees the points */
typedef struct { int clear; unsigned char *points; } Decoded;

/* wanted: the size to which the picture is scaled. 0: it is there; else what libwebp says, a VP8StatusCode of its webp/decode.h */
int webp_read(const unsigned char *from, unsigned bytes, Size wanted, Decoded *to);
