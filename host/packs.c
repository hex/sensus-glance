/* SPDX-License-Identifier: MIT */
#include "packs.h"
#include <bearssl.h>
#include "log.h"
#include "tile.h"

enum { BLOCK = 32768 };                                  /* bytes that are read at once */
enum { IDLE, BUSY, OVER };                               /* of the thread */

static BYTE there[PACK_MOST];                            /* by the number of the pack, as the next two. Only the thread that has the folder looks at it */
static BYTE counted[PACK_MOST];                          /* its SHA-256 was counted again in this run */
static BYTE doubted[PACK_MOST];                          /* atomic */
static int state;                                        /* atomic too */
static int have_kb, all_kb;                              /* for Qt's thread */

static int same(const wchar_t *a, const wchar_t *b)
{
  while (*a && *a == *b) { a++; b++; }
  return *a == *b;
}

static int tally(void)                                   /* how many are there */
{
  int many = 0;
  DWORD have = 0, all = 0;
  for (int i = 0; i < pack_count(); i++) {
    all += pack_entry(i)->bytes;
    if (there[i]) { have += pack_entry(i)->bytes; many++; }
  }
  have_kb = have / 1000;
  all_kb = all / 1000;
  return many;
}

int packs_have(void) { return have_kb; }
int packs_all(void) { return all_kb; }

/* ---- the start ---- */

static int listed_as(const WIN32_FIND_DATAW *file)       /* the number of the pack that has this name and size; -1: none */
{
  wchar_t name[32];
  if (file->nFileSizeHigh) return -1;
  for (int i = 0; i < pack_count(); i++) {
    wsprintfW(name, L"%s.pack", pack_entry(i)->name);
    if (same(name, file->cFileName) && file->nFileSizeLow == pack_entry(i)->bytes) return i;
  }
  return -1;
}

void packs_begin(void)
{
  WIN32_FIND_DATAW fd;
  wchar_t path[320];
  wsprintfW(path, L"%sdata\\pictures", tile_base());
  CreateDirectoryW(path, 0);
  wsprintfW(path, L"%sdata\\pictures\\*", tile_base());
  HANDLE h = FindFirstFileW(path, &fd);
  if (h != INVALID_HANDLE_VALUE) {
    do {
      int pack = listed_as(&fd);
      if (pack >= 0) { there[pack] = 1; continue; }
      wsprintfW(path, L"%sdata\\pictures\\%s", tile_base(), fd.cFileName);
      DeleteFileW(path);
    } while (FindNextFileW(h, &fd));
    FindClose(h);
  }
  ihu_log(L"[packs] %d of %d packs are there", tally(), pack_count());
}

/* ---- a pack that gives no picture ---- */

void packs_doubt(int pack) { __atomic_store_n(&doubted[pack], 1, __ATOMIC_RELAXED); }

static int fits(int pack)                                /* its bytes on the disk are those of the list */
{
  static BYTE block[BLOCK];
  br_sha256_context hash;
  BYTE sum[br_sha256_SIZE];
  wchar_t path[320];
  DWORD got;
  pack_path(pack, L"pack", path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  br_sha256_init(&hash);
  while (ReadFile(f, block, sizeof block, &got, 0) && got) br_sha256_update(&hash, block, got);
  CloseHandle(f);
  br_sha256_out(&hash, sum);
  return !memcmp(sum, pack_entry(pack)->sha256, sizeof sum);
}

static int any_doubt(void)                               /* one that counting can settle */
{
  int any = 0;
  for (int i = 0; i < pack_count(); i++) {
    if (!__atomic_load_n(&doubted[i], __ATOMIC_RELAXED)) continue;
    if (there[i] && !counted[i]) any = 1;
    else __atomic_store_n(&doubted[i], 0, __ATOMIC_RELAXED);
  }
  return any;
}

static void settle_doubts(void)
{
  wchar_t path[320];
  for (int i = 0; i < pack_count(); i++) {
    if (!there[i] || counted[i] || !__atomic_load_n(&doubted[i], __ATOMIC_RELAXED)) continue;
    counted[i] = 1;
    if (fits(i)) continue;
    pack_path(i, L"pack", path);
    DeleteFileW(path);
    there[i] = 0;
    ihu_log(L"[packs] A pack on the disk is damaged, and goes");
  }
}

/* ---- the thread ---- */

static DWORD work(void *unused)
{
  (void)unused;
  settle_doubts();
  __atomic_store_n(&state, OVER, __ATOMIC_RELEASE);
  return 0;
}

int packs_local(void)
{
  int now = __atomic_load_n(&state, __ATOMIC_ACQUIRE);
  if (now == BUSY) return 1;
  if (now == OVER) { __atomic_store_n(&state, IDLE, __ATOMIC_RELAXED); tally(); }
  if (!any_doubt()) return 0;
  __atomic_store_n(&state, BUSY, __ATOMIC_RELEASE);
  if (host_thread(work, 0)) return 1;
  __atomic_store_n(&state, IDLE, __ATOMIC_RELAXED);
  return 0;
}
