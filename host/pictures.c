/* SPDX-License-Identifier: MIT */
#include "pictures.h"
#include "tile.h"
#include "picture_table.inc"                             /* PACK and PICTURE */

enum { END_OF_FILE = 38 };                               /* ERROR_HANDLE_EOF */

static int same(const wchar_t *a, const wchar_t *b)
{
  while (*a && *a == *b) { a++; b++; }
  return *a == *b;
}

int pack_count(void) { return sizeof PACK / sizeof *PACK; }
const PackEntry *pack_entry(int pack) { return PACK + pack; }
void pack_path(int pack, const wchar_t *end, wchar_t to[320]) { wsprintfW(to, L"%sdata\\pictures\\%s.%s", tile_base(), PACK[pack].name, end); }

const PictureEntry *picture_find(const wchar_t *name)
{
  for (int i = 0; i < (int)(sizeof PICTURE / sizeof *PICTURE); i++) if (same(PICTURE[i].name, name)) return PICTURE + i;
  return 0;
}

BYTE *picture_bytes(const PictureEntry *p)
{
  wchar_t path[320];
  DWORD got = 0;
  pack_path(p->pack, L"pack", path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  BYTE *b = LocalAlloc(LMEM_FIXED, p->bytes);
  int ok = b && SetFilePointer(f, p->offset, 0, FILE_BEGIN) == p->offset && ReadFile(f, b, p->bytes, &got, 0);
  DWORD error = ok ? END_OF_FILE : GetLastError();       /* a read past the end is no failure: it gets less */
  CloseHandle(f);
  if (ok && got == p->bytes) return b;
  ihu_free(b);
  SetLastError(error);
  return 0;
}
