/* SPDX-License-Identifier: MIT
 * The pictures that the package does not have. Their list is compiled in: tools/picture_table.py makes it out of pictures/list.json. Their bytes, WebP
 * files, lie one after the other in packs, data\pictures\<pack>.pack. Any thread. */
#pragma once
#include <ihu/ihu.h>
#include "webp.h"
typedef struct { const wchar_t *name; int pack; DWORD offset, bytes; Size size; } PictureEntry;
const PictureEntry *picture_find(const wchar_t *name);   /* "img/p-day"; 0: the list has no such name */
BYTE *picture_bytes(const PictureEntry *p);              /* its WebP file, for ihu_free. 0: it cannot be had, and GetLastError says why */
