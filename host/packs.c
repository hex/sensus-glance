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
static int have_kb, all_kb, stills_have_kb, stills_all_kb, many, reached;        /* many: how many packs are there; reached: one of the three */
static BYTE seen[PACK_MOST];                             /* `there`, as it was then */

static int came[PACK_WAYS];                              /* how many packs, in this run. As `there` */

static int same(const wchar_t *a, const wchar_t *b)
{
  while (*a && *a == *b) { a++; b++; }
  return *a == *b;
}

static void tally(void)
{
  DWORD have = 0, all = 0, stills_have = 0, stills_all = 0;
  many = 0;
  memcpy(seen, there, sizeof seen);
  for (int i = 0; i < pack_count(); i++) {
    DWORD bytes = pack_entry(i)->bytes, here = there[i] ? bytes : 0;
    int still = !pack_entry(i)->road.text[0];
    all += bytes;
    have += here;
    if (still) { stills_all += bytes; stills_have += here; }
    many += there[i];
  }
  have_kb = have / 1000;
  all_kb = all / 1000;
  stills_have_kb = stills_have / 1000;
  stills_all_kb = stills_all / 1000;
  reached = have == all ? ALL : stills_have == stills_all ? STILLS : SOME;
}

/* Never the size or the time of one pack: the size tells its road, the road of the first download the hour, and that the position by the sun. So the log has
 * no line for a pack, and none for the only one that has come since the line before. Nor the size or the time of several: the sizes of the packs are public, so the sum of
 * some of them tells which they were, and the time says about the same once the speed of the connection is known. A stick and the network have one number together, and are
 * told only as words: with a number of its own, one of them could differ from the line before by a single pack */
static void tell(int before)                             /* before: what was reached at the last look */
{
  static const wchar_t *const FROM[PACK_WAYS] = { [FROM_STICK] = L"a stick", [FROM_NETWORK] = L"the network" };
  static int told;                                       /* how many had come */
  wchar_t from[40];
  int n = 0, all = 0;
  if (reached <= before) return;
  for (int i = 0; i < PACK_WAYS; i++) {
    if (!came[i]) continue;
    n += wsprintfW(from + n, L"%s%s", n ? L" and " : L"", FROM[i]);
    all += came[i];
  }
  if (all - told > 1) ihu_log(L"[packs] All %spictures are there. In this run from %s: %d packs", reached == ALL ? L"" : L"still ", from, all);
  told = all;
}

int packs_have(void) { return have_kb; }
int packs_all(void) { return all_kb; }
int packs_stills_have(void) { return stills_have_kb; }
int packs_stills_all(void) { return stills_all_kb; }
int packs_complete(void) { return reached == ALL; }
int packs_stills_there(void) { return reached >= STILLS; }

int packs_road_there(const RoadName *road)
{
  for (int i = 0; i < pack_count(); i++) if (road_same(&pack_entry(i)->road, road)) return seen[i];
  return 0;
}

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

typedef enum { FITS, DIFFERS, GONE, UNREAD } Count;      /* GONE: no such file, or no such folder. UNREAD: not all of its bytes could be had, and GetLastError says why. Its SHA-256 is not known then, so it is no other */

static Count fits(int pack)                              /* whether its bytes on the disk are those of the list */
{
  br_sha256_context hash;
  BYTE sum[br_sha256_SIZE];
  wchar_t path[320];
  DWORD got;
  int read;
  pack_path(pack, L"pack", path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return GetLastError() == 2 || GetLastError() == 3 ? GONE : UNREAD;
  br_sha256_init(&hash);
  while ((read = ReadFile(f, block, sizeof block, &got, 0)) && got) br_sha256_update(&hash, block, got);
  DWORD error = GetLastError();
  CloseHandle(f);
  if (!read) { SetLastError(error); return UNREAD; }
  br_sha256_out(&hash, sum);
  return memcmp(sum, pack_entry(pack)->sha256, sizeof sum) ? DIFFERS : FITS;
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
    Count count = fits(i);
    if (count == UNREAD) ihu_log(L"[packs] A pack on the disk cannot be read: error %u", GetLastError());
    if (count == GONE) there[i] = 0;                       /* nothing to delete, and it is fetched again */
    if (count != DIFFERS) continue;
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

int packs_next(const RoadName *wanted, const RoadName *ahead, const BYTE without[PACK_MOST])
{
  int first = -1, its_rank = 0;
  for (int i = 0; i < pack_count(); i++) {
    if (there[i] || without[i]) continue;
    int r = rank(&pack_entry(i)->road, wanted, ahead);
    if (first < 0 || r < its_rank) { first = i; its_rank = r; }
  }
  return first;
}

int packs_room(int pack)
{
  static int said;                                       /* atomic: Qt's thread asks, and that of the sticks */
  wchar_t path[320];
  wsprintfW(path, L"%sdata\\pictures", tile_base());       /* a disk that was full when the app began has no such folder, and says nothing of one that is not there */
  DWORD is = GetFileAttributesW(path);
  if (is == 0xffffffff ? !CreateDirectoryW(path, 0) : !(is & 0x10)) return 0;      /* 0x10: a directory. A file of that name is no folder */
  int free_mb = keep_free_mb(L"pictures");
  if (free_mb >= 0) return free_mb > (int)(pack_entry(pack)->bytes >> 20) + SPARE_MB;
  if (!__atomic_exchange_n(&said, 1, __ATOMIC_RELAXED)) ihu_log(L"[packs] The disk does not say how much of it is free");
  return 1;                                              /* all packs take 42 MB, once. Else none would ever come */
}

/* ---- one pack on its way to the disk ---- */

static struct { HANDLE file; int pack; PackWay way; DWORD bytes; br_sha256_context hash; } hand;       /* file 0: none is on its way */

void pack_drop(void)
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

int pack_open(int pack, PackWay way)
{
  wchar_t path[320];
  pack_path(pack, L"part", path);
  HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  hand.file = f;
  hand.pack = pack;
  hand.way = way;
  hand.bytes = 0;
  br_sha256_init(&hand.hash);
  return 1;
}

static PackWord pack_close(void)                           /* all its bytes are written */
{
  int (*move)(const wchar_t *, const wchar_t *) = (int (*)(const wchar_t *, const wchar_t *))core(L"MoveFileW");
  BYTE sum[br_sha256_SIZE];
  wchar_t part[320], path[320];
  if (!FlushFileBuffers(hand.file)) { pack_drop(); return PACK_NOT_WRITTEN; }
  br_sha256_out(&hand.hash, sum);
  if (memcmp(sum, pack_entry(hand.pack)->sha256, sizeof sum)) { pack_drop(); return PACK_WRONG; }
  CloseHandle(hand.file);
  hand.file = 0;
  pack_path(hand.pack, L"part", part);
  pack_path(hand.pack, L"pack", path);
  DeleteFileW(path);                                     /* a damaged one that could not go while Qt read from it */
  if (move && move(part, path)) {
    there[hand.pack] = 1;
    came[hand.way]++;
    return PACK_THERE;
  }
  DWORD error = GetLastError();
  DeleteFileW(part);
  SetLastError(error);
  return PACK_NOT_WRITTEN;
}

PackWord pack_add(const BYTE *bytes, DWORD n)
{
  DWORD put = 0, all = pack_entry(hand.pack)->bytes;
  if (n > all - hand.bytes) { pack_drop(); return PACK_WRONG; }
  if (!WriteFile(hand.file, bytes, n, &put, 0) || put != n) { pack_drop(); return PACK_NOT_WRITTEN; }
  br_sha256_update(&hand.hash, bytes, n);
  hand.bytes += n;
  return hand.bytes < all ? PACK_GOES_ON : pack_close();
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

static PackWord copy(HANDLE from, int pack)              /* PACK_WRONG too when the stick was pulled out: this pack is then the network's, or the next run's */
{
  DWORD got;
  PackWord word = PACK_GOES_ON;
  if (GetFileSize(from, 0) != pack_entry(pack)->bytes) return PACK_WRONG;
  if (!pack_open(pack, FROM_STICK)) return PACK_NOT_WRITTEN;
  while (word == PACK_GOES_ON) {
    if (ReadFile(from, block, sizeof block, &got, 0) && got) word = pack_add(block, got);
    else { pack_drop(); word = PACK_WRONG; }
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
  for (memcpy(without, passed, sizeof without); (pack = packs_next(&job.wanted, &job.ahead, without)) >= 0; without[pack] = 1) {
    HANDLE from = on_a_stick(pack, name, sticks);
    if (from == INVALID_HANDLE_VALUE) continue;
    int room = packs_room(pack);
    PackWord word = room ? copy(from, pack) : PACK_NOT_WRITTEN;
    DWORD error = GetLastError();
    CloseHandle(from);
    if (word == PACK_THERE) return 0;
    if (!room) return LOOK_MS;
    if (word == PACK_NOT_WRITTEN) { ihu_log(L"[packs] The disk does not take what is on the stick: error %u", error); return REST_MS; }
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
