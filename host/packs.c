/* SPDX-License-Identifier: MIT */
#include "packs.h"
#include <bearssl.h>
#include "core.h"
#include "keep.h"
#include "log.h"
#include "tile.h"

enum { BLOCK = 32768 };                                  /* bytes that are read at once */
enum { STICKS = 4, STICK_NAME = 32 };                    /* that are looked at; letters of a stick's folder, "UH1" */
enum { LOOK_MS = 10000, REST_MS = 300000 };              /* from one look at the sticks to the next; the same after the disk has refused a pack */
enum { IDLE, BUSY, OVER };                               /* of the thread */

static BYTE there[PACK_MOST];                            /* by the number of the pack, as the next three. Only the thread that has the folder looks at it */
static BYTE counted[PACK_MOST];                          /* its SHA-256 was counted again in this run */
static BYTE passed[PACK_MOST];                           /* its file on a stick is damaged: not looked at again in this run */
static BYTE doubted[PACK_MOST];                          /* atomic */
static int state;                                        /* atomic too */
static struct { RoadName wanted, ahead; DWORD rest; } job;       /* for the thread; rest: from it, the ms until the next look at the sticks */
static BYTE block[BLOCK];                                /* the thread's too */

/* For Qt's thread */
enum { SOME, STILLS, ALL };                              /* of the packs are there: STILLS is all still pictures */
static int have_kb, all_kb, many, reached;               /* many: how many packs are there; reached: one of the three */

typedef enum { FROM_STICK, WAYS } Way;
static struct { int packs; DWORD bytes, ms; } came[WAYS];        /* in this run. As `there` */

static int same(const wchar_t *a, const wchar_t *b)
{
  while (*a && *a == *b) { a++; b++; }
  return *a == *b;
}

static void tally(void)
{
  DWORD have = 0, all = 0;
  int stills = 1;
  many = 0;
  for (int i = 0; i < pack_count(); i++) {
    all += pack_entry(i)->bytes;
    if (there[i]) { have += pack_entry(i)->bytes; many++; }
    else if (!pack_entry(i)->road.text[0]) stills = 0;
  }
  have_kb = have / 1000;
  all_kb = all / 1000;
  reached = many == pack_count() ? ALL : stills ? STILLS : SOME;
}

/* Never the size or the time of one pack: the size tells its road, the road of the first download the hour, and that the position by the sun. So the log has
 * no line for a pack, and none for the only one that has come since the line before */
static void tell(int before)                             /* before: what was reached at the last look */
{
  static const wchar_t *const FROM[WAYS] = { [FROM_STICK] = L"a stick" };
  static int told;                                       /* how many had come */
  wchar_t text[200];
  int n = 0, all = 0, ways = 0;
  if (reached <= before) return;
  for (int i = 0; i < WAYS; i++) {
    if (!came[i].packs) continue;
    all += came[i].packs;
    n += wsprintfW(text + n, L"%s from %s: %d packs", ways++ ? L";" : L"", FROM[i], came[i].packs);
    if (came[i].packs > 1) n += wsprintfW(text + n, L", %d MB in %d s", (came[i].bytes + 500000) / 1000000, (came[i].ms + 500) / 1000);
  }
  if (all - told > 1) ihu_log(L"[packs] All %spictures are there. In this run%s", reached == ALL ? L"" : L"still ", text);
  told = all;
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
  tally();
  ihu_log(L"[packs] %d of %d packs are there", many, pack_count());
}

/* ---- a pack that gives no picture ---- */

void packs_doubt(int pack) { __atomic_store_n(&doubted[pack], 1, __ATOMIC_RELAXED); }

static int fits(int pack)                                /* its bytes on the disk are those of the list */
{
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

/* ---- which comes next ---- */

static int rank(const RoadName *road, const RoadName *wanted, const RoadName *ahead)
{
  return !road->text[0] ? 0 : road_same(road, wanted) ? 1 : road_same(road, ahead) ? 2 : 3;
}

/* The still pictures, the road that is wanted, that of the next drive, the rest; each in the order of the list. -1: all are there, but for those of `without` */
static int next(const RoadName *wanted, const RoadName *ahead, const BYTE without[PACK_MOST])
{
  int first = -1, its_rank = 0;
  for (int i = 0; i < pack_count(); i++) {
    if (there[i] || without[i]) continue;
    int r = rank(&pack_entry(i)->road, wanted, ahead);
    if (first < 0 || r < its_rank) { first = i; its_rank = r; }
  }
  return first;
}

static int has_room(int pack) { return keep_free_mb(L"pictures") > (int)(pack_entry(pack)->bytes >> 20) + SPARE_MB; }

/* ---- one pack on its way to the disk ---- */

typedef enum { GOES_ON, THERE, WRONG, NOT_WRITTEN } Word;
static struct { HANDLE file; int pack; Way way; DWORD bytes, began; br_sha256_context hash; } hand;       /* file 0: none is on its way */

static void pack_drop(void)                              /* nothing of it stays. GetLastError stays as it was */
{
  DWORD error = GetLastError();
  wchar_t path[320];
  if (!hand.file) return;
  CloseHandle(hand.file);
  hand.file = 0;
  pack_path(hand.pack, L"part", path);
  DeleteFileW(path);
  SetLastError(error);
}

static int pack_open(int pack, Way way)                  /* 0: the disk does not take it, and GetLastError says why */
{
  wchar_t path[320];
  pack_path(pack, L"part", path);
  HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  hand.file = f;
  hand.pack = pack;
  hand.way = way;
  hand.bytes = 0;
  hand.began = GetTickCount();
  br_sha256_init(&hand.hash);
  return 1;
}

static Word pack_close(void)                             /* all its bytes are written */
{
  int (*move)(const wchar_t *, const wchar_t *) = (int (*)(const wchar_t *, const wchar_t *))core(L"MoveFileW");
  BYTE sum[br_sha256_SIZE];
  wchar_t part[320], path[320];
  if (!FlushFileBuffers(hand.file)) { pack_drop(); return NOT_WRITTEN; }
  br_sha256_out(&hand.hash, sum);
  if (memcmp(sum, pack_entry(hand.pack)->sha256, sizeof sum)) { pack_drop(); return WRONG; }
  CloseHandle(hand.file);
  hand.file = 0;
  pack_path(hand.pack, L"part", part);
  pack_path(hand.pack, L"pack", path);
  DeleteFileW(path);                                     /* a damaged one that could not go while Qt read from it */
  if (move && move(part, path)) {
    there[hand.pack] = 1;
    came[hand.way].packs++;
    came[hand.way].bytes += hand.bytes;
    came[hand.way].ms += GetTickCount() - hand.began;
    return THERE;
  }
  DWORD error = GetLastError();
  DeleteFileW(part);
  SetLastError(error);
  return NOT_WRITTEN;
}

/* The next bytes of the pack that is on its way. After every word but GOES_ON it is on its way no more, and only after THERE anything of it is on the disk */
static Word pack_add(const BYTE *bytes, DWORD n)
{
  DWORD put = 0, all = pack_entry(hand.pack)->bytes;
  if (n > all - hand.bytes) { pack_drop(); return WRONG; }
  if (!WriteFile(hand.file, bytes, n, &put, 0) || put != n) { pack_drop(); return NOT_WRITTEN; }
  br_sha256_update(&hand.hash, bytes, n);
  hand.bytes += n;
  return hand.bytes < all ? GOES_ON : pack_close();
}

/* ---- from a stick ---- */

static int find_sticks(wchar_t name[STICKS][STICK_NAME])         /* how many have the folder. The unit shows each as \UH and a number */
{
  WIN32_FIND_DATAW fd;
  wchar_t path[320];
  int found = 0;
  HANDLE h = FindFirstFileW(L"\\UH*", &fd);
  if (h == INVALID_HANDLE_VALUE) return 0;
  do {
    if (ihu_wcslen(fd.cFileName) >= STICK_NAME) continue;
    wsprintfW(path, L"\\%s\\Glance-pictures", fd.cFileName);
    if (GetFileAttributesW(path) != 0xffffffff) wsprintfW(name[found++], L"%s", fd.cFileName);
  } while (found < STICKS && FindNextFileW(h, &fd));
  FindClose(h);
  return found;
}

static HANDLE on_a_stick(int pack, wchar_t name[STICKS][STICK_NAME], int sticks)
{
  wchar_t path[320];
  for (int i = 0; i < sticks; i++) {
    wsprintfW(path, L"\\%s\\Glance-pictures\\%s.pack", name[i], pack_entry(pack)->name);
    HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
    if (f != INVALID_HANDLE_VALUE) return f;
  }
  return INVALID_HANDLE_VALUE;
}

static Word copy(HANDLE from, int pack)                  /* WRONG too when the stick was pulled out: this pack is then the network's, or the next run's */
{
  DWORD got;
  Word word = GOES_ON;
  if (GetFileSize(from, 0) != pack_entry(pack)->bytes) return WRONG;
  if (!pack_open(pack, FROM_STICK)) return NOT_WRITTEN;
  while (word == GOES_ON) {
    if (ReadFile(from, block, sizeof block, &got, 0) && got) word = pack_add(block, got);
    else { pack_drop(); word = WRONG; }
  }
  return word;
}

/* One pack at most, for by then another road may be wanted. The ms until the next look */
static DWORD from_a_stick(void)
{
  wchar_t name[STICKS][STICK_NAME];
  BYTE without[PACK_MOST];
  int sticks = find_sticks(name), pack;
  if (!sticks) return LOOK_MS;
  for (memcpy(without, passed, sizeof without); (pack = next(&job.wanted, &job.ahead, without)) >= 0; without[pack] = 1) {
    HANDLE from = on_a_stick(pack, name, sticks);
    if (from == INVALID_HANDLE_VALUE) continue;
    int room = has_room(pack);
    Word word = room ? copy(from, pack) : NOT_WRITTEN;
    DWORD error = GetLastError();
    CloseHandle(from);
    if (word == THERE) return 0;
    if (!room) return LOOK_MS;
    if (word == NOT_WRITTEN) { ihu_log(L"[packs] The disk does not take what is on the stick: error %u", error); return REST_MS; }
    passed[pack] = 1;
    ihu_log(L"[packs] A file on the stick is damaged: left out in this run");
  }
  return LOOK_MS;
}

/* ---- the thread ---- */

static DWORD work(void *unused)
{
  (void)unused;
  settle_doubts();
  job.rest = from_a_stick();
  __atomic_store_n(&state, OVER, __ATOMIC_RELEASE);
  return 0;
}

int packs_local(const RoadName *wanted, const RoadName *ahead)
{
  static DWORD looked;
  int now = __atomic_load_n(&state, __ATOMIC_ACQUIRE);
  if (now == BUSY) return 1;
  if (now == OVER) { __atomic_store_n(&state, IDLE, __ATOMIC_RELAXED); looked = GetTickCount(); }
  int before = reached;
  tally();
  tell(before);
  if (!any_doubt() && (reached == ALL || GetTickCount() - looked < job.rest)) return 0;
  job.wanted = *wanted;
  job.ahead = *ahead;
  __atomic_store_n(&state, BUSY, __ATOMIC_RELEASE);
  if (host_thread(work, 0)) return 1;
  __atomic_store_n(&state, IDLE, __ATOMIC_RELAXED);
  looked = GetTickCount();
  job.rest = LOOK_MS;
  return 0;
}
