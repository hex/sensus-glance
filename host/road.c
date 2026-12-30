/* SPDX-License-Identifier: MIT */
#include "road.h"
#include "core.h"
#include "jpeg.h"
#include "log.h"
#include "tile.h"

enum { HEAD = 54, JPEG_MOST = 4 << 20, NAME_MOST = 80 };        /* a bitmap's head; bytes of a sheet; letters of a file's name */
enum { KEPT = 4, ROAD_MB = 60, SPARE_MB = 600 };         /* roads on the disk at most; what one takes there, and what stays free beside it: road.h */

static RoadName job, held;                               /* the thread reads them while busy: then nobody writes them */
static int state, stop, written, silent;                 /* a RoadState; all four are atomic */
static struct { DWORD read, decode, write, flush; } took;       /* ms of the job's sheets, for the log: only the thread has them */

static DWORD since(DWORD *then)                          /* ms from then to now, which is then from here on */
{
  DWORD now = GetTickCount(), ms = now - *then;
  *then = now;
  return ms;
}

/* ---- names ---- */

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

static int by_the_sky(const RoadName *a, const RoadName *b)       /* they differ in the hour or the weather alone */
{
  RoadName look = road_told(a), other = road_told(b);
  return road_same(&look, &other) && !road_same(a, b);
}

int road_silent(void) { return __atomic_load_n(&silent, __ATOMIC_RELAXED); }

void road_files(const RoadName *name, wchar_t to[320])
{
  wsprintfW(to, L"%sdata\\road\\%s", tile_base(), name->text);
  for (; *to; to++) if (*to == '\\') *to = '/';
}

static int road_of(const wchar_t *file, RoadName *to)    /* "comfort-day-b.bmp" is of comfort-day. 0: the file is no sheet of a road */
{
  int n = (int)ihu_wcslen(file), dash = n;
  if (n < 5 || memcmp(file + n - 4, L".bmp", 4 * sizeof *file)) return 0;
  while (dash > 0 && file[dash] != '-') dash--;
  return dash > 0 && road_name(file, dash, to);
}

/* ---- one sheet: a bitmap of 24 bits a point, the lowest row first. The four bytes that nobody uses in its head say which JPEG it was made from ---- */

static void put32(BYTE *to, DWORD v) { for (int i = 0; i < 4; i++) to[i] = (BYTE)(v >> 8 * i); }

static DWORD print_of(const BYTE *b, DWORD bytes)        /* FNV-1a */
{
  DWORD h = 2166136261u;
  while (bytes--) h = (h ^ *b++) * 16777619u;
  return h;
}

static int is_there(const wchar_t *path, DWORD print)
{
  BYTE head[HEAD], size[4], made_from[4];
  DWORD got = 0;
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  put32(size, GetFileSize(f, 0));
  put32(made_from, print);
  int ok = ReadFile(f, head, HEAD, &got, 0) && got == HEAD && !memcmp(head + 2, size, 4) && !memcmp(head + 6, made_from, 4);
  CloseHandle(f);
  return ok;
}

static int write_rows(HANDLE f, const Picture *p)
{
  static BYTE out[JPEG_SIDE * 3 * 8];                    /* some rows at a time: a second whole picture would take as much memory again */
  int row = (p->wide * 3 + 3) & ~3, used = 0;
  DWORD put = 0;
  for (int y = p->high - 1; y >= 0; y--) {
    const BYTE *from = p->points + y * p->wide * 3;
    BYTE *to = out + used;
    for (int x = 0; x < p->wide; x++, from += 3, to += 3) { to[0] = from[2]; to[1] = from[1]; to[2] = from[0]; }
    while (to < out + used + row) *to++ = 0;
    used += row;
    if (y && used + row <= (int)sizeof out) continue;
    if (!WriteFile(f, out, used, &put, 0) || put != (DWORD)used) return 0;
    used = 0;
  }
  return 1;
}

static int write_bitmap(const wchar_t *path, const Picture *p, DWORD print)
{
  BYTE head[HEAD] = { 'B', 'M' };
  DWORD put = 0, points = ((p->wide * 3 + 3) & ~3) * p->high, at = GetTickCount();
  put32(head + 2, HEAD + points);
  put32(head + 6, print);
  head[10] = HEAD; head[14] = 40; head[26] = 1; head[28] = 24;
  put32(head + 18, p->wide);
  put32(head + 22, p->high);
  put32(head + 34, points);
  HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(f, head, HEAD, &put, 0) && put == HEAD && write_rows(f, p);
  took.write += since(&at);
  ok = ok && FlushFileBuffers(f);
  DWORD error = GetLastError();
  took.flush += since(&at);
  CloseHandle(f);
  if (!ok) { DeleteFileW(path); SetLastError(error); }
  return ok;
}

/* Beside its place first, then renamed: what has a sheet's name is whole. 0: it is not there, and the log says why */
static int unpack_sheet(const WIN32_FIND_DATAW *file, int *there)
{
  wchar_t path[320], part[320], name[NAME_MOST];
  DWORD bytes = 0, at = GetTickCount();
  int n = (int)ihu_wcslen(file->cFileName) - 4;          /* without ".jpg" */
  Picture p;
  if (n >= NAME_MOST || file->nFileSizeHigh || file->nFileSizeLow > JPEG_MOST) { ihu_log(L"[road] a sheet of %s is too large", road_told(&job).text); return 0; }
  memcpy(name, file->cFileName, n * sizeof *name);
  name[n] = 0;
  wsprintfW(path, L"%sqml\\run\\%s", tile_dir(), file->cFileName);
  BYTE *jpeg = ihu_read_file(path, &bytes);
  if (!jpeg) { ihu_log(L"[road] a sheet of %s cannot be read: error %u", road_told(&job).text, GetLastError()); return 0; }
  DWORD print = print_of(jpeg, bytes);
  took.read += since(&at);
  wsprintfW(path, L"%sdata\\road\\%s.bmp", tile_base(), name);
  if (is_there(path, print)) { ihu_free(jpeg); ++*there; return 1; }
  since(&at);
  int ok = jpeg_read(jpeg, bytes, &p);
  took.decode += since(&at);
  ihu_free(jpeg);
  if (!ok) { ihu_log(L"[road] a sheet of %s is no JPEG of at most %d points a side, or the memory is not there", road_told(&job).text, JPEG_SIDE); return 0; }
  int (*move)(const wchar_t *, const wchar_t *) = (int (*)(const wchar_t *, const wchar_t *))core(L"MoveFileW");
  wsprintfW(part, L"%sdata\\road\\part", tile_base());
  ok = write_bitmap(part, &p, print);
  if (ok) { DeleteFileW(path); ok = move && move(part, path); }
  if (!ok) ihu_log(L"[road] a sheet of %s cannot be written: error %u", road_told(&job).text, GetLastError());
  else __atomic_add_fetch(&written, 1, __ATOMIC_RELAXED);
  jpeg_free(&p);
  return ok;
}

/* ---- a road ---- */

typedef struct { RoadName road; FILETIME first; } Kept;  /* a road on the disk, and when the first of its sheets was written */
static Kept others[2 * KEPT];                            /* those beside the job's */
static int many;
static RoadName goes;

static int earlier(FILETIME a, FILETIME b) { return a.hi < b.hi || (a.hi == b.hi && a.lo < b.lo); }

static void drop(const wchar_t *file)
{
  wchar_t path[320];
  wsprintfW(path, L"%sdata\\road\\%s", tile_base(), file);
  DeleteFileW(path);
}

static void each_file(void (*with)(const WIN32_FIND_DATAW *))
{
  WIN32_FIND_DATAW fd;
  wchar_t path[320];
  wsprintfW(path, L"%sdata\\road\\*", tile_base());
  HANDLE h = FindFirstFileW(path, &fd);
  if (h == INVALID_HANDLE_VALUE) return;
  do if (ihu_wcslen(fd.cFileName) < NAME_MOST) with(&fd); while (FindNextFileW(h, &fd));
  FindClose(h);
}

static void tally(const WIN32_FIND_DATAW *file)          /* what is no sheet of a road goes: half a sheet that a run before has left */
{
  RoadName road;
  int i = 0;
  if (!road_of(file->cFileName, &road)) { drop(file->cFileName); return; }
  if (road_same(&road, &job)) return;
  while (i < many && !road_same(&others[i].road, &road)) i++;
  if (i == (int)(sizeof others / sizeof *others)) { drop(file->cFileName); return; }      /* more roads than this app leaves there */
  if (i == many) others[many++] = (Kept){ road, file->ftLastWriteTime };
  else if (earlier(file->ftLastWriteTime, others[i].first)) others[i].first = file->ftLastWriteTime;
}

static void clear(const WIN32_FIND_DATAW *file)
{
  RoadName road;
  if (road_of(file->cFileName, &road) && road_same(&road, &goes)) drop(file->cFileName);
}

static int free_mb(void)                                 /* of the disk; -1: it does not say */
{
  struct { DWORD lo, hi; } mine = { 0, 0 }, size, all;
  wchar_t path[320];
  int (*get)(const wchar_t *, void *, void *, void *) = (int (*)(const wchar_t *, void *, void *, void *))core(L"GetDiskFreeSpaceExW");
  wsprintfW(path, L"%sdata\\road", tile_base());
  if (!get || !get(path, &mine, &size, &all)) return -1;
  return mine.hi >> 18 ? 1 << 30 : (int)(mine.hi << 12 | mine.lo >> 20);
}

static void make_room(void)                              /* for the job's road: another one goes only for that, the one that was written first */
{
  wchar_t path[320];
  wsprintfW(path, L"%sdata\\road", tile_base());
  CreateDirectoryW(path, 0);
  many = 0;
  each_file(tally);
  while (many >= KEPT || (many && free_mb() < ROAD_MB + SPARE_MB)) {
    int first = -1;
    for (int i = 0; i < many; i++) if (!road_same(&others[i].road, &held) && (first < 0 || earlier(others[i].first, others[first].first))) first = i;
    if (first < 0) return;
    goes = others[first].road;
    each_file(clear);
    if (!road_silent()) ihu_log(L"[road] One of %s goes: one of %s needs its room", road_told(&goes).text, road_told(&job).text);
    others[first] = others[--many];
  }
}

static DWORD unpack(void *unused)
{
  WIN32_FIND_DATAW fd;
  wchar_t path[320];
  DWORD began = GetTickCount();
  int sheets = 0, there = 0, ok = 1, stopped = 0;
  (void)unused;
  took.read = took.decode = took.write = took.flush = 0;
  make_room();
  wsprintfW(path, L"%sqml\\run\\%s-*.jpg", tile_dir(), job.text);
  HANDLE h = FindFirstFileW(path, &fd);
  if (h != INVALID_HANDLE_VALUE) {
    do {
      stopped = __atomic_load_n(&stop, __ATOMIC_RELAXED);
      ok = !stopped && unpack_sheet(&fd, &there);
      sheets += ok;
    } while (ok && FindNextFileW(h, &fd));
    FindClose(h);
  }
  ok = ok && sheets;
  int said = (!ok && !stopped) || !road_silent();
  if (said && ok) ihu_log(L"[road] %s: %d sheets, %d of them were there, %u ms: %u to read, %u to decode, %u to write, %u to flush", road_told(&job).text, sheets, there, GetTickCount() - began,
                  took.read, took.decode, took.write, took.flush);
  else if (said) ihu_log(L"[road] %s: %s after %d sheets", road_told(&job).text, stopped ? L"stopped" : L"it cannot be had,", sheets);
  __atomic_store_n(&state, ok ? ROAD_READY : stopped ? ROAD_STOPPED : ROAD_FAILED, __ATOMIC_RELEASE);
  return 0;
}

int road_unpack(const RoadName *name, const RoadName *page)
{
  if (__atomic_load_n(&state, __ATOMIC_ACQUIRE) != ROAD_IDLE) return 0;
  __atomic_store_n(&silent, by_the_sky(&job, name), __ATOMIC_RELAXED);
  job = *name;
  held = *page;
  __atomic_store_n(&stop, 0, __ATOMIC_RELAXED);
  __atomic_store_n(&state, ROAD_BUSY, __ATOMIC_RELEASE);
  if (host_thread(unpack, 0)) return 1;
  __atomic_store_n(&state, ROAD_IDLE, __ATOMIC_RELEASE);
  return 0;
}

void road_stop(const RoadName *next)
{
  if (by_the_sky(&job, next)) __atomic_store_n(&silent, 1, __ATOMIC_RELAXED);
  __atomic_store_n(&stop, 1, __ATOMIC_RELAXED);
}

int road_written(void) { return __atomic_load_n(&written, __ATOMIC_RELAXED); }

RoadState road_state(void)
{
  RoadState now = __atomic_load_n(&state, __ATOMIC_ACQUIRE);
  if (now != ROAD_BUSY) __atomic_store_n(&state, ROAD_IDLE, __ATOMIC_RELEASE);
  return now;
}
