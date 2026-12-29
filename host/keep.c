/* SPDX-License-Identifier: MIT */
#include "keep.h"
#include "tile.h"

static void path_of(const wchar_t *name, wchar_t to[320]) { wsprintfW(to, L"%sdata\\%s", tile_base(), name); }

int keep_read(const wchar_t *name, void *to, DWORD most)
{
  wchar_t path[320];
  DWORD got = 0;
  path_of(name, path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return -1;
  DWORD size = GetFileSize(f, 0), wanted = size < most ? size : most;
  int ok = ReadFile(f, to, wanted, &got, 0) && got == wanted;
  CloseHandle(f);
  return ok ? (int)size : -1;
}

int keep_write(const wchar_t *name, const void *from, DWORD bytes)
{
  wchar_t path[320];
  DWORD put = 0;
  path_of(name, path);
  HANDLE f = CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 0, 0, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);      /* in place: over one that is there it needs no room on a full disk */
  if (f != INVALID_HANDLE_VALUE && GetFileSize(f, 0) > bytes) {      /* not this app's file. Emptied first, or its end would stay */
    CloseHandle(f);
    f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  }
  if (f == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(f, from, bytes, &put, 0) && put == bytes;
  DWORD error = GetLastError();
  FlushFileBuffers(f);
  CloseHandle(f);
  if (!ok) SetLastError(error);
  return ok;
}
