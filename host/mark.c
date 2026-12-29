/* SPDX-License-Identifier: MIT */
#include "mark.h"
#include "log.h"
#include "tile.h"

enum { VERSION_MOST = 32, LATE_MOST = 16 };              /* LATE_MOST: more than there are names */
static const wchar_t *late[LATE_MOST];                   /* its mark should be gone, and the disk has not deleted it yet */

static void path_of(const wchar_t *name, wchar_t to[320]) { wsprintfW(to, L"%sdata\\asking-%s", tile_base(), name); }

static DWORD version_bytes(char to[VERSION_MOST])
{
  const wchar_t *v = tile_version();
  DWORD n = 0;
  for (; v[n] && n < VERSION_MOST; n++) to[n] = (char)v[n];
  return n;
}

/* where the name is in late, or a free place there */
static const wchar_t **late_place(const wchar_t *name)
{
  const wchar_t **at = 0;
  for (int i = 0; i < LATE_MOST; i++) {
    if (late[i] == name) return late + i;
    if (!late[i] && !at) at = late + i;
  }
  return at;
}

int mark_ends(const wchar_t *name)
{
  wchar_t path[320];
  char mine[VERSION_MOST], there[VERSION_MOST + 1];
  DWORD n = version_bytes(mine), got = 0;
  path_of(name, path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  if (!ReadFile(f, there, sizeof there, &got, 0)) got = 0;
  CloseHandle(f);
  if (got < n || memcmp(mine, there, n)) return 0;
  return got == n ? 1 : got == n + 1 && there[n] == '+' ? 2 : 0;
}

int mark_put(const wchar_t *name)
{
  wchar_t path[320];
  char mine[VERSION_MOST + 1];
  DWORD n = version_bytes(mine), put = 0;
  int late_one = *late_place(name) == name;              /* of this run, and it came to a good end */
  if (!late_one && mark_ends(name)) mine[n++] = '+';
  path_of(name, path);
  HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL | 0x80000000 /* FILE_FLAG_WRITE_THROUGH */, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(f, mine, n, &put, 0) && put == n;
  FlushFileBuffers(f);                                   /* the unit itself may be gone in a moment */
  CloseHandle(f);
  if (!ok) DeleteFileW(path);                            /* half a mark tells the next run nothing */
  else *late_place(name) = 0;                            /* one that was still to be deleted is this one now */
  return ok;
}

/* A mark that stays would leave its part out of the next run, so one that the disk does not delete is tried again: marks_again */
void mark_drop(const wchar_t *name)
{
  wchar_t path[320];
  const wchar_t **at = late_place(name);
  int stayed = *at == name;
  path_of(name, path);
  int stays = !DeleteFileW(path);
  if (stays && !stayed) ihu_log(L"[%s] its mark is not deleted yet, and while it is there the next run leaves it out: error %u", name, GetLastError());
  if (stayed && !stays) ihu_log(L"[%s] its mark is deleted now", name);
  *at = stays ? name : 0;
}

void marks_again(void)
{
  for (int i = 0; i < LATE_MOST; i++) if (late[i]) mark_drop(late[i]);
}
