/* SPDX-License-Identifier: MIT
 * The program's side of the app: it keeps the number on the disk, because the unit may end an app at any moment and without a word.
 * The kit's tile.cpp is the view program; it calls on_start and the others at the moments that kit/host/tile.h names, and count_keep when
 * main.qml says `counted` (host/page.def). An app whose page needs no program has no host/ at all. */
#include "tile.h"
#include "log.h"

static void file(wchar_t *path) { wsprintfW(path, L"%sdata\\count", tile_base()); }      /* data\ stays over an update of the app */

void count_keep(int n)
{
  wchar_t path[320];
  DWORD put = 0;
  file(path);
  HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, 0, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);   /* in place: needs no room on a full disk */
  if (f == INVALID_HANDLE_VALUE || !WriteFile(f, &n, sizeof n, &put, 0) || put != sizeof n) ihu_log(L"[count] cannot be saved: error %u", GetLastError());
  if (f != INVALID_HANDLE_VALUE) { FlushFileBuffers(f); CloseHandle(f); }
}

/* once: the page is loaded */
void on_start(void)
{
  wchar_t path[320];
  DWORD got = 0;
  int n = 0;
  file(path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return;
  if (ReadFile(f, &n, sizeof n, &got, 0) && got == sizeof n && n > 0) { ihu_log(L"[count] given back: %d", n); tile_set("back", n); }
  CloseHandle(f);
}
