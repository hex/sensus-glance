/* SPDX-License-Identifier: MIT */
#include "life.h"
#include "clock.h"
#include "log.h"
#include "tile.h"

enum { LIFE_KIND = 0x3146494c, LOOK_MS = 500, STILL_MS = 3000, TELL_MS = 10000, LOST_MS = 30000 };
typedef struct { DWORD kind; int state, ended; DWORD uptime; Clock at; } Life;      /* data\alive */

static struct {
  int busy;                                              /* the lock of the next three and of data\alive */
  int begun, over, trouble;
  int state;                                             /* of the tile; this and the next are atomic */
  DWORD beat;                                            /* when Qt's thread was there last */
  int call;                                              /* Qt's thread is in a call of the car; atomic too */
} life;

static void lock(void) { while (__atomic_exchange_n(&life.busy, 1, __ATOMIC_ACQUIRE)) Sleep(1); }
static void unlock(void) { __atomic_store_n(&life.busy, 0, __ATOMIC_RELEASE); }
static void path_of(wchar_t to[320]) { wsprintfW(to, L"%sdata\\alive", tile_base()); }

/* CE may begin its clock up to three minutes before zero */
static DWORD uptime(void) { DWORD t = GetTickCount(); return t >= (DWORD)-180000 ? 0 : t / 1000; }

/* "hidden, 610 s after the unit started, 2026-12-28 14:02:31 UTC" */
static void describe(const Life *l, wchar_t to[BEFORE_TEXT])
{
  const wchar_t *state = l->state == TILE_COLLAPSED ? L"hidden" : l->state == TILE_HALF ? L"open tile" : l->state == TILE_FULL ? L"full screen" : L"not placed";
  wsprintfW(to, L"%s, %u s after the unit started, %04d-%02d-%02d %02d:%02d:%02d UTC", state, l->uptime,
            l->at.year, l->at.month, l->at.day, l->at.hour, l->at.minute, l->at.second);
}

static int save(const Life *l)
{
  wchar_t path[320];
  DWORD put = 0;
  path_of(path);
  HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, 0, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);      /* in place: needs no room on a full disk */
  if (f == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(f, l, sizeof *l, &put, 0) && put == sizeof *l;
  FlushFileBuffers(f);
  CloseHandle(f);
  return ok;
}

/* From either thread. After the last word there is no other */
static void tell(int ended)
{
  wchar_t text[BEFORE_TEXT];
  lock();
  if (life.begun && !life.over) {
    Life l = { LIFE_KIND, __atomic_load_n(&life.state, __ATOMIC_RELAXED), ended, uptime(), clock_now() };
    life.over = ended;
    if (!save(&l) && !life.trouble++) ihu_log(L"[alive] data\\alive cannot be written: error %u", GetLastError());
    describe(&l, text);
    if (!ended) ihu_log(L"[alive] %s", text);
  }
  unlock();
}

static DWORD watch(void *arg)
{
  DWORD told = GetTickCount(), since = 0;
  int still = 0;                                         /* the window's thread is, since then, and it has been said */
  (void)arg;
  for (;;) {
    DWORD slept = GetTickCount();                        /* only the sleep is measured: this thread's own work, a slow disk too, is no stop */
    Sleep(LOOK_MS);
    DWORD now = GetTickCount();
    int held = (int)(now - slept) - LOOK_MS;
    if (held > STILL_MS) {
      ihu_log(L"[alive] The app was stopped for %d s", (held + 500) / 1000);
      __atomic_store_n(&life.beat, now, __ATOMIC_RELAXED);       /* the other thread was stopped too */
      still = 0;
      continue;
    }
    int quiet = (int)(now - __atomic_load_n(&life.beat, __ATOMIC_RELAXED));
    if (!still && quiet > STILL_MS) {
      still = 1;
      since = now - quiet;
      ihu_log(L"[alive] The window's thread has been still for %d s", quiet / 1000);
    } else if (still && quiet < STILL_MS) {
      still = 0;
      ihu_log(L"[alive] The window's thread goes on, after %d s", (int)(now - quiet - since + 500) / 1000);
    }
    if (quiet > LOST_MS && __atomic_load_n(&life.call, __ATOMIC_RELAXED)) {      /* the page stands still for as long. Still without a call is the unit's doing, and is only written down */
      ihu_log(L"[alive] A call of the car has not come back for %d s: the app ends", quiet / 1000);
      host_fail();
    }
    if (now - told >= TELL_MS) { told = now; tell(0); }
  }
}

void life_begin(wchar_t before[BEFORE_TEXT])
{
  wchar_t path[320], text[BEFORE_TEXT];
  Life l;
  DWORD got = 0;
  path_of(path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  int known = f != INVALID_HANDLE_VALUE && GetFileSize(f, 0) == sizeof l && ReadFile(f, &l, sizeof l, &got, 0) && got == sizeof l && l.kind == LIFE_KIND;
  if (f != INVALID_HANDLE_VALUE) CloseHandle(f);
  if (known) describe(&l, text);
  if (!known) wsprintfW(before, L"No run before this one is known");
  else if (l.ended) wsprintfW(before, L"The run before ended in good order: %s", text);       /* with the time: two such runs in a row are told apart by it */
  else wsprintfW(before, L"The run before ended without a word: %s", text);
  ihu_log(L"[before] %s", before);
  life_beat();
  life.begun = 1;
  tell(0);
  host_thread(watch, 0);
}

void life_beat(void) { __atomic_store_n(&life.beat, GetTickCount(), __ATOMIC_RELAXED); }
void life_call(int open) { life_beat(); __atomic_store_n(&life.call, open, __ATOMIC_RELAXED); }      /* the beat: the 30 s count from here, not from a stillness before */

void life_state(int state)
{
  if (__atomic_exchange_n(&life.state, state, __ATOMIC_RELAXED) != state) tell(0);
}

void life_end(void) { tell(1); }
