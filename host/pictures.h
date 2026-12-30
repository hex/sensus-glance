/* SPDX-License-Identifier: MIT
 * The pictures that the package does not have. Their list is compiled in: tools/picture_table.py makes it out of pictures/list.json. Their bytes, WebP
 * files, lie one after the other in packs, data\pictures\<pack>.pack. Any thread. */
#pragma once
#include <ihu/ihu.h>
#include "road.h"
#include "webp.h"
enum { PACK_MOST = 64, PACK_NAME = 16 };                 /* there are no more packs than this; letters of a name: tools/picture_table.py sees to both */
typedef struct { const wchar_t *name; DWORD bytes; BYTE sha256[32]; RoadName road; } PackEntry;   /* road: whose sheets are in it, "" for still pictures */
int pack_count(void);
const PackEntry *pack_entry(int pack);                   /* from 0 on, in the order of the list */
void pack_path(int pack, const wchar_t *end, wchar_t to[320]);   /* its place on the disk. end: "pack", or "part" while it is written */
typedef struct { const wchar_t *name; int pack; DWORD offset, bytes; Size size; } PictureEntry;
const PictureEntry *picture_find(const wchar_t *name);   /* "img/p-day"; 0: the list has no such name */
BYTE *picture_bytes(const PictureEntry *p);              /* its WebP file, for ihu_free. 0: it cannot be had, and GetLastError says why */
