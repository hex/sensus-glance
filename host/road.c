/* SPDX-License-Identifier: MIT */
#include "road.h"
#include "core.h"
#include "log.h"
#include "tile.h"

int road_name(const wchar_t *text, int length, RoadName *to)
{
  static const RoadName none;
  *to = none;
  if (length >= ROAD_NAME) return 0;
  for (int i = 0; i < length; i++) if ((text[i] < 'a' || text[i] > 'z') && text[i] != '-') return 0;
  memcpy(to->text, text, length * sizeof *text);
  return 1;
}

int road_same(const RoadName *a, const RoadName *b) { return !memcmp(a, b, sizeof *a); }

RoadName road_told(const RoadName *name)
{
  RoadName look = { L"" };
  for (int i = 0; name->text[i] && name->text[i] != '-'; i++) look.text[i] = name->text[i];
  return look;
}

int road_silent(const RoadName *before, const RoadName *now)
{
  RoadName look = road_told(before), other = road_told(now);
  return road_same(&look, &other) && !road_same(before, now);
}

/* ---- data\road ---- */

static DWORD clear(void *unused)
{
  int (*remove)(const wchar_t *) = (int (*)(const wchar_t *))core(L"RemoveDirectoryW");
  WIN32_FIND_DATAW fd;
  wchar_t path[320];
  int files = 0;
  (void)unused;
  wsprintfW(path, L"%sdata\\road\\*", tile_base());
  HANDLE h = FindFirstFileW(path, &fd);
  if (h != INVALID_HANDLE_VALUE) {
    do {
      wsprintfW(path, L"%sdata\\road\\%s", tile_base(), fd.cFileName);
      files += DeleteFileW(path) != 0;
    } while (FindNextFileW(h, &fd));
    FindClose(h);
  }
  wsprintfW(path, L"%sdata\\road", tile_base());
  if (remove && remove(path)) ihu_log(L"[road] data\\road is gone, with %d files", files);
  else ihu_log(L"[road] data\\road does not go yet: error %u, after %d files", GetLastError(), files);
  return 0;
}

void road_leftovers(void)
{
  wchar_t path[320];
  wsprintfW(path, L"%sdata\\asking-unpack", tile_base());
  DeleteFileW(path);
  wsprintfW(path, L"%sdata\\road", tile_base());
  if (GetFileAttributesW(path) != 0xffffffff) host_thread(clear, 0);
}
