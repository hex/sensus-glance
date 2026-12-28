/* SPDX-License-Identifier: MIT
 * The car's values, one row of the table for each source of them. All of these functions only read.
 *
 * The unit's DLLs are its own business: a call may be missing, may write more than it did in the one unit where this was read, or may end the app.
 * So a source's first call in a run stands under a mark on the disk, data\asking-<name>, that goes when the call has come back; whoever finds a mark
 * of its own version at the start leaves that source out. */
#include "sources.h"
#include "decode.h"
#include "log.h"
#include "tile.h"

enum { ROOM = 1024, RAW_MOST = 48, SLOW_MS = 100 };

typedef struct { const wchar_t *name; void *at; } Function;
typedef struct { const wchar_t *label; signed char size; BYTE at, count; } Field;       /* size -1: a byte with a sign */
typedef struct Source {
  const wchar_t *name, *dll;
  Function *needs;
  DWORD every;                                           /* ms from one question to the next */
  int known;                                             /* the bytes of its block */
  const Field *fields;
  int (*ask)(struct Source *, int first);                /* fills raw; how many bytes there were, or -1: the unit has no such object */
  SourceState state;
  const wchar_t *why;                                    /* what keeps it UNTRIED */
  DWORD asked;
  int bytes;
  BYTE raw[RAW_MOST];
} Source;

static BYTE room[ROOM] __attribute__((aligned(8)));      /* the unit writes in here only */

/* ---- LIVE and MORE: QVICIFCarSignal of QtVictoriaIF.dll ---- */

typedef void (*Getter)(void *self, void *out);           /* a method that returns a struct */

/* How many bytes the getter writes. Two different fillings: a byte that is written, but equals the one, differs from the other */
static int measure(Getter get, void *car)
{
  static BYTE other[ROOM] __attribute__((aligned(8)));
  int n = ROOM;
  memset(room, 0x5a, ROOM);
  memset(other, 0xa5, ROOM);
  get(car, room);
  get(car, other);
  while (n && room[n - 1] == 0x5a && other[n - 1] == 0xa5) n--;
  return n;
}

static int ask_signals(Source *s, int first)
{
  static void *car;                                      /* one object for both getters */
  int n = s->bytes;
  Getter get = (Getter)s->needs[2].at;
  if (!car) {
    void *made = ((void *(*)(void))s->needs[0].at)();
    if (!made) return -1;
    ((void (*)(void *))s->needs[1].at)(made);
    car = made;
  }
  if (first) n = measure(get, car);
  else { memset(room, 0, ROOM); get(car, room); }
  memcpy(s->raw, room, n < RAW_MOST ? n : RAW_MOST);
  return n;
}

static Function live_needs[] = { { L"?GetInstance@QVICIFCarSignal@@SAPAV1@XZ" }, { L"?Initialize@QVICIFCarSignal@@QAAXXZ" },
                                 { L"?GetInfo@QVICIFCarSignal@@QBA?AUQVICIF_CarSignal_Info@@XZ" }, { 0 } };
static Function more_needs[] = { { L"?GetInstance@QVICIFCarSignal@@SAPAV1@XZ" }, { L"?Initialize@QVICIFCarSignal@@QAAXXZ" },
                                 { L"?GetInfoExtension@QVICIFCarSignal@@QBA?AUQVICIF_CarSignal_Info_Extension@@XZ" }, { 0 } };
static const Field live_fields[] = { { L"0:", 4, 0, 1 }, { L"4:", -1, 4, 1 }, { L"5:", 1, 5, 4 }, { L"9:", 1, 9, 3 }, { L"12:", 4, 12, 3 }, { L"24:", 4, 24, 4 }, { 0 } };
static const Field more_fields[] = { { L"0:", 1, 0, 5 }, { L"5:", 1, 5, 4 }, { L"9:", 1, 9, 1 }, { L"10:", 1, 10, 4 }, { 0 } };

/* ---- SETTINGS: APS_UserDataSetting of AppSettingLib.dll. An object for each question, as the unit's own program does it ---- */

static int ask_settings(Source *s, int first)
{
  (void)first;
  const Function *f = s->needs;
  int fuel[2];
  ((void *(*)(void *))f[0].at)(room);
  for (int i = 0; i < TYRES; i++) s->raw[i] = (BYTE)((int (*)(void *, int))f[2].at)(room, i);      /* only the low byte counts */
  fuel[0] = ((int (*)(void *))f[3].at)(room);
  fuel[1] = ((int (*)(void *))f[4].at)(room);
  ((void (*)(void *))f[1].at)(room);
  memcpy(s->raw + TYRES, fuel, sizeof fuel);
  return SETTINGS_BYTES;
}

static Function settings_needs[] = { { L"??0APS_UserDataSetting@@QAA@XZ" }, { L"??1APS_UserDataSetting@@UAA@XZ" }, { L"?GetTirePressure@APS_UserDataSetting@@QAAEE@Z" },
                                     { L"?GetCurrentFuelConsumption@APS_UserDataSetting@@QAAHXZ" }, { L"?GetAvgFuelConsumption@APS_UserDataSetting@@QAAHXZ" }, { 0 } };
static const Field settings_fields[] = { { L"tyres ", 1, 0, 4 }, { L"fuel ", 4, 4, 2 }, { 0 } };

/* ---- the table ---- */

static Source source[SOURCES] = {
  [LIVE] = { L"live", L"QtVictoriaIF.dll", live_needs, 1000, LIVE_BYTES, live_fields, ask_signals },
  [MORE] = { L"more", L"QtVictoriaIF.dll", more_needs, 1000, MORE_BYTES, more_fields, ask_signals },
  [SETTINGS] = { L"settings", L"AppSettingLib.dll", settings_needs, 2000, SETTINGS_BYTES, settings_fields, ask_settings },
};

/* ---- the mark of a first call ---- */

enum { VERSION_MOST = 32 };
static void mark_path(const Source *s, wchar_t to[320]) { wsprintfW(to, L"%sdata\\asking-%s", tile_base(), s->name); }

static DWORD version_bytes(char to[VERSION_MOST])
{
  const wchar_t *v = tile_version();
  DWORD n = 0;
  for (; v[n] && n < VERSION_MOST; n++) to[n] = (char)v[n];
  return n;
}

static int marked(const Source *s)                       /* by a run of this version */
{
  wchar_t path[320];
  char mine[VERSION_MOST], there[VERSION_MOST];
  DWORD n = version_bytes(mine), got = 0;
  mark_path(s, path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  if (!ReadFile(f, there, sizeof there, &got, 0)) got = 0;
  CloseHandle(f);
  return got == n && !memcmp(mine, there, n);
}

static int mark_put(const Source *s)
{
  wchar_t path[320];
  char mine[VERSION_MOST];
  DWORD n = version_bytes(mine), put = 0;
  mark_path(s, path);
  HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL | 0x80000000 /* FILE_FLAG_WRITE_THROUGH */, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(f, mine, n, &put, 0) && put == n;
  FlushFileBuffers(f);                                   /* the unit itself may be gone in a moment */
  CloseHandle(f);
  return ok;
}

static void mark_drop(const Source *s)
{
  wchar_t path[320];
  mark_path(s, path);
  if (!DeleteFileW(path)) ihu_log(L"[%s] its mark stays, and the next run will leave it out: error %u", s->name, GetLastError());
}

/* ---- asking ---- */

static int found(Source *s)                              /* all that it needs is there */
{
  HANDLE dll = LoadLibraryW(s->dll);
  if (!dll) { ihu_log(L"[%s] %s: error %u", s->name, s->dll, GetLastError()); return 0; }
  for (Function *f = s->needs; f->name; f++)
    if (!(f->at = GetProcAddressW(dll, f->name))) { ihu_log(L"[%s] %s has no %s", s->name, s->dll, f->name); return 0; }
  return 1;
}

/* Every call of the car's functions in a run comes after this one of the same source has gone well */
static SourceState first(Source *s)
{
  if (!unit_car_calls()) { s->why = L"Not asked: this is not an IHU 3.2"; return UNTRIED; }
  if (!mark_put(s)) { s->why = L"Not asked: the disk takes no mark"; return UNTRIED; }
  int n = found(s) ? s->ask(s, 1) : -1;
  mark_drop(s);
  if (n < 0) return ABSENT;
  s->bytes = n;
  return n == s->known ? WORKS : ODD;
}

static int turn(Source *s)
{
  SourceState was = s->state;
  const wchar_t *why = s->why;
  BYTE before[RAW_MOST];
  wchar_t line[RAW_TEXT], says[SAYS_TEXT];
  memcpy(before, s->raw, sizeof before);
  DWORD began = GetTickCount();
  if (s->state == UNTRIED) s->state = first(s);
  else s->ask(s, 0);
  DWORD took = GetTickCount() - began;
  if (took > SLOW_MS) ihu_log(L"[%s] asking took %u ms", s->name, took);
  int id = s - source, news = s->state != was || s->why != why;
  if (news) { source_says(id, says); ihu_log(L"[%s] %s", s->name, says); }
  if (s->state != was || memcmp(before, s->raw, sizeof before)) {
    source_raw(id, line);
    if (line[0]) ihu_log(L"[%s] %s", s->name, line);
    news = 1;
  }
  return news;
}

void sources_begin(void)
{
  for (Source *s = source; s < source + SOURCES; s++) {
    wchar_t says[SAYS_TEXT];
    if (!marked(s)) continue;
    s->state = SKIPPED;
    source_says(s - source, says);
    ihu_log(L"[%s] %s", s->name, says);
  }
}

int sources_beat(void)
{
  DWORD now = GetTickCount();
  for (Source *s = source; s < source + SOURCES; s++) {
    if (s->state == ABSENT || s->state == SKIPPED || now - s->asked < s->every) continue;
    s->asked = now;
    return turn(s);                                      /* the others at the next beats: a slow call holds the page */
  }
  return 0;
}

void sources_ask_now(void)
{
  for (Source *s = source; s < source + SOURCES; s++) {
    if (s->state != WORKS && s->state != ODD) continue;
    s->asked = GetTickCount();
    turn(s);
  }
}

/* ---- telling ---- */

const BYTE *source_block(SourceId id) { return source[id].state == WORKS ? source[id].raw : 0; }

void source_raw(SourceId id, wchar_t to[RAW_TEXT])
{
  const Source *s = source + id;
  int n = 0;
  to[0] = 0;
  if (s->state == ODD) {
    n = wsprintfW(to, L"%d bytes:", s->bytes);
    for (int i = 0; i < s->bytes && i < RAW_MOST; i++) n += wsprintfW(to + n, L" %02x", s->raw[i]);
  }
  if (s->state != WORKS) return;
  for (const Field *f = s->fields; f->label; f++) {
    n += wsprintfW(to + n, L"%s%s", n ? L" " : L"", f->label);
    for (int i = 0; i < f->count; i++) {
      const BYTE *b = s->raw + f->at + i * (f->size == 4 ? 4 : 1);
      int v = f->size < 0 ? (signed char)*b : *b;
      if (f->size == 4) memcpy(&v, b, 4);
      n += wsprintfW(to + n, L"%s%d", i ? L" " : L"", v);
    }
  }
}

void source_says(SourceId id, wchar_t to[SAYS_TEXT])
{
  const Source *s = source + id;
  switch (s->state) {
    case UNTRIED: wsprintfW(to, L"%s", s->why ? s->why : L"Not asked yet"); break;
    case WORKS: wsprintfW(to, L"Works"); break;
    case ABSENT: wsprintfW(to, L"This unit does not have it"); break;
    case SKIPPED: wsprintfW(to, L"Left out: it ended the app before"); break;
    case ODD: wsprintfW(to, L"%d bytes, not %d: raw only", s->bytes, s->known); break;
  }
}
