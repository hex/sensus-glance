/* SPDX-License-Identifier: MIT
 * The car's values, one row of the table for each source of them. All of these functions only read.
 *
 * The unit's DLLs are its own business: a call may be missing, may write more than it did in the one unit where this was read, or may end the app.
 * So a source's first call in a run stands under a mark on the disk, data\asking-<name>, that goes when the call has come back; whoever finds a mark
 * of its own version at the start leaves that source out. Later calls have no mark: one of them that ends the app is asked again by the next run.
 * And a mark says when the app ended, not who ended it: the position's stands until its first call back, while the other sources are asked.
 * The gateway is asked by a tap only, and each of its questions is a first one: its mark stands from before the connection until the check is over. */
#include "sources.h"
#include "decode.h"
#include "gateway.h"
#include "life.h"
#include "log.h"
#include "tile.h"

enum { ROOM = 1024, RAW_MOST = 48, SLOW_MS = 100, WAIT_MS = 30000, AGAIN_MS = 1000 };

typedef struct { const wchar_t *name; void *at; } Function;
typedef struct { const wchar_t *label; signed char size; BYTE at, count; } Field;       /* size -1: a byte with a sign */
typedef struct Source {
  const wchar_t *name, *dll;
  Function *needs;
  DWORD every;                                           /* ms from one question to the next */
  int known;                                             /* the bytes of its block */
  const Field *fields;
  int (*ask)(struct Source *, int first);                /* fills raw; how many bytes there were, or -1: it is not asked again in this run */
  SourceState state;
  const wchar_t *note;                                   /* instead of the usual words for its state */
  DWORD asked;
  int stays;                                             /* its mark should be gone, and the disk has not deleted it yet */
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

/* ---- SETTINGS: APS_UserDataSetting of AppSettingLib.dll. An object for each question: whether an older one would follow the car is not known ---- */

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

/* ---- POSITION: QVICIFLocation of QtVictoriaIF.dll. It is asked once and then calls back, on a thread of its own ---- */

typedef struct { int longitude, latitude; BYTE unknown[6], year, month, day, hour, minute, second, more[4]; } Fix;
typedef char fix_size[sizeof(Fix) == 24 ? 1 : -1];
static const wchar_t WAITING[] = L"Asked, nothing yet", EMPTY[] = L"It comes, but empty", COMES[] = L"It comes", NOTHING[] = L"Asked, nothing in 30 s";

static struct { int busy, fresh; Fix last; } post;       /* from that thread to Qt's */
static Motion motion;

static void nothing(void) {}
static void fix_comes(void *self, Fix fix)               /* 24 bytes by value */
{
  (void)self;
  while (__atomic_exchange_n(&post.busy, 1, __ATOMIC_ACQUIRE)) Sleep(1);
  post.last = fix;
  post.fresh = 1;
  __atomic_store_n(&post.busy, 0, __ATOMIC_RELEASE);
}
/* a C++ object with virtual functions, of which the second gets the position. How many there are is not known: the others do nothing */
#define N nothing
static void *const listener_table[24] = { N, fix_comes, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N };
#undef N
static struct { void *const *table; } listener = { listener_table };

static Function position_needs[] = { { L"?GetInstance@QVICIFLocation@@SAPAV1@XZ" }, { L"?Initialize@QVICIFLocation@@QAAXXZ" },
                                     { L"?SetOnEventCallback@QVICIFLocation@@QAA_NPAVAbstractQVICIFLocationCallback@@@Z" }, { L"?RequestGNSSData@QVICIFLocation@@QBA_N_N@Z" },
                                     { L"?SetOffEventCallback@QVICIFLocation@@QAA_NXZ" }, { 0 } };
static const Field no_fields[] = { { 0 } };              /* it has no raw numbers to tell */

static void mark_drop(Source *s);
static void listen_no_more(const Source *s) { ((int (*)(void *))s->needs[4].at)(((void *(*)(void))s->needs[0].at)()); }

static int ask_position(Source *s, int first)
{
  static DWORD began;
  const Function *f = s->needs;
  int fresh;
  Fix fix;
  if (first) {
    void *unit = ((void *(*)(void))f[0].at)();
    if (!unit) return -1;
    ((void (*)(void *))f[1].at)(unit);
    int on = ((int (*)(void *, void *))f[2].at)(unit, &listener) & 0xff;                   /* of a C++ bool only the low byte counts */
    int wanted = on ? ((int (*)(void *, int))f[3].at)(unit, 1) & 0xff : 0;
    if (!wanted) { if (on) ((int (*)(void *))f[4].at)(unit); s->note = L"The unit refuses it"; return -1; }
    s->note = WAITING;
    began = GetTickCount();
    return 0;
  }
  while (__atomic_exchange_n(&post.busy, 1, __ATOMIC_ACQUIRE)) Sleep(1);
  fix = post.last;
  fresh = post.fresh;
  post.fresh = 0;
  __atomic_store_n(&post.busy, 0, __ATOMIC_RELEASE);
  int there = fix.longitude || fix.latitude;             /* 0, 0 is in the sea: no satellites yet */
  if (fresh && there) {
    Place p = { fix.longitude, fix.latitude, fix.hour * 3600 + fix.minute * 60 + fix.second };
    motion_add(&motion, p, GetTickCount());
  }
  const wchar_t *note = s->note;
  if (note != COMES && fresh) note = there ? COMES : EMPTY;
  if (s->note == WAITING && note != WAITING) mark_drop(s);       /* where it would end the app is in its first call back */
  s->note = note;
  if (note != WAITING || GetTickCount() - began < WAIT_MS) return 0;
  listen_no_more(s);                                     /* a first call back with no mark on the disk could end the app in every run */
  mark_drop(s);
  s->note = NOTHING;
  return -1;
}

Speed source_speed(void) { return motion_speed(&motion, GetTickCount()); }

/* ---- GATEWAY: gateway.c's one question to the engine, on a thread of its own. It waits for a tap, and each tap's question has a mark ---- */

static wchar_t outcome[SAYS_TEXT];                       /* of the last tap */

/* Why the engine may not be asked now, or 0. Without a speed nobody knows whether the car stands */
static const wchar_t *forbids(void)
{
  Speed car = source_speed();
  if (!car.known) return L"unknown if the car is parked";
  if (car.kmh) return L"the car is moving";
  return tile_shown() ? 0 : L"the page was shut";
}

static void answer_says(const GatewayAnswer *a, wchar_t to[SAYS_TEXT])
{
  switch (a->state) {
    case GW_NO_NETWORK: wsprintfW(to, L"No network, error %u", a->error); break;
    case GW_BLOCKED: wsprintfW(to, L"Blocked by the unit, error %u", a->error); break;
    case GW_NOT_REACHED: wsprintfW(to, L"Gateway not reached, error %u", a->error); break;
    case GW_CLOSED: wsprintfW(to, L"Reached, but closed before admission"); break;
    case GW_NOT_ADMITTED: wsprintfW(to, L"Not admitted, code 0x%02x", a->code); break;
    case GW_NO_REPLY: wsprintfW(to, L"Admitted, but no valid reply"); break;
    case GW_REFUSED: wsprintfW(to, L"Refused by the engine, code 0x%02x", a->code); break;
    case GW_ANSWERED: wsprintfW(to, L"Manifold pressure %d kPa, absolute", a->kpa); break;
  }
}

static void answer_log(const GatewayAnswer *a)
{
  wchar_t code[12] = L"-", kpa[12] = L"-";
  if (a->code >= 0) wsprintfW(code, L"0x%02x", a->code);
  if (a->kpa >= 0) wsprintfW(kpa, L"%d", a->kpa);
  ihu_log(L"[gateway] state %d, error %u, code %s, kPa %s, %u ms", a->state, a->error, code, kpa, a->ms);
}

static int ask_gateway(Source *s, int first)
{
  static const wchar_t *ended;                           /* why it was ended before its answer */
  GatewayAnswer a;
  if (first) { ended = 0; gateway_ask() /* not busy: no tap comes here before the last check is over */; s->note = WAITING; return 0; }
  int over = gateway_answer(&a);
  if (over && !ended) { answer_log(&a); answer_says(&a, outcome); }
  if (!over && !ended && (ended = forbids())) over = gateway_end();      /* once: it may hold the page for half a second */
  if (!over) return 0;
  if (ended) wsprintfW(outcome, L"Ended: %s", ended);
  mark_drop(s);
  s->note = outcome;
  return -1;
}

/* ---- the table ---- */

static Source source[SOURCES] = {
  [LIVE] = { L"live", L"QtVictoriaIF.dll", live_needs, 1000, LIVE_BYTES, live_fields, ask_signals },
  [MORE] = { L"more", L"QtVictoriaIF.dll", more_needs, 1000, MORE_BYTES, more_fields, ask_signals },
  [SETTINGS] = { L"settings", L"AppSettingLib.dll", settings_needs, 2000, SETTINGS_BYTES, settings_fields, ask_settings },
  [POSITION] = { L"position", L"QtVictoriaIF.dll", position_needs, 200, 0, no_fields, ask_position },
  [GATEWAY] = { L"gateway", 0, 0, 100, 0, no_fields, ask_gateway },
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

static int mark_put(Source *s)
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
  if (!ok) DeleteFileW(path);                            /* half a mark tells the next run nothing */
  else s->stays = 0;                                     /* one that was still to be deleted is this one now */
  return ok;
}

/* A mark that stays would leave its source out of the next run, so one that the disk does not delete is tried again: marks_again */
static void mark_drop(Source *s)
{
  wchar_t path[320];
  int stayed = s->stays;
  mark_path(s, path);
  s->stays = !DeleteFileW(path);
  if (s->stays && !stayed) ihu_log(L"[%s] its mark is not deleted yet, and while it is there the next run leaves this source out: error %u", s->name, GetLastError());
  if (stayed && !s->stays) ihu_log(L"[%s] its mark is deleted now", s->name);
}

/* ---- asking ---- */

static int found(Source *s)                              /* all that it needs is there */
{
  if (!s->dll) return 1;                                 /* gateway.c looks for its own */
  HANDLE dll = LoadLibraryW(s->dll);
  if (!dll) { ihu_log(L"[%s] %s: error %u", s->name, s->dll, GetLastError()); return 0; }
  for (Function *f = s->needs; f->name; f++)
    if (!(f->at = GetProcAddressW(dll, f->name))) { ihu_log(L"[%s] %s has no %s", s->name, s->dll, f->name); return 0; }
  return 1;
}

static int ask(Source *s, int first)
{
  DWORD began = GetTickCount();
  life_call(1);
  int n = s->ask(s, first);
  life_call(0);
  DWORD took = GetTickCount() - began;
  if (took > SLOW_MS) ihu_log(L"[%s] asking took %u ms", s->name, took);
  return n;
}

/* Every call of the car's functions in a run comes after this one of the same source has gone well */
static SourceState first(Source *s)
{
  if (!unit_car_calls()) { s->note = L"Not asked: this is not an IHU 3.2"; return UNTRIED; }
  s->note = 0;
  if (!mark_put(s)) { s->note = L"Not asked: the disk takes no mark"; return ABSENT; }       /* once: every try writes to the disk */
  int n = found(s) ? ask(s, 1) : -1;
  if (s->note != WAITING) mark_drop(s);
  if (n < 0) return ABSENT;
  s->bytes = n;
  return n == s->known ? WORKS : ODD;
}

static int turn(Source *s)
{
  SourceState was = s->state;
  const wchar_t *note = s->note;
  BYTE before[RAW_MOST];
  wchar_t line[RAW_TEXT], says[SAYS_TEXT];
  memcpy(before, s->raw, sizeof before);
  if (s->state == UNTRIED) s->state = first(s);
  else if (ask(s, 0) < 0) s->state = ABSENT;
  int id = s - source, news = s->state != was || s->note != note;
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

static void marks_again(void)
{
  for (Source *s = source; s < source + SOURCES; s++) if (s->stays) mark_drop(s);
}

int sources_beat(void)
{
  static DWORD again;
  DWORD now = GetTickCount();
  if (now - again >= AGAIN_MS) { again = now; marks_again(); }
  for (Source *s = source; s < source + SOURCES; s++) {
    if (s->state == ABSENT || s->state == SKIPPED || now - s->asked < s->every) continue;
    if (s->state == UNTRIED && s == source + GATEWAY) continue;      /* source_ask_gateway alone begins it */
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

void source_ask_gateway(void)
{
  Source *s = source + GATEWAY;
  if (s->state == SKIPPED || s->state == WORKS) return;  /* left out, or not answered yet */
  const wchar_t *why = forbids();
  if (why) {
    wsprintfW(outcome, L"Not asked: %s", why);
    s->note = outcome;
    ihu_log(L"[%s] %s", s->name, outcome);
    return;
  }
  s->state = UNTRIED;
  turn(s);
}

void sources_end(void)
{
  Source *s = source + POSITION, *asked = source + GATEWAY;
  marks_again();
  if (asked->state == WORKS && gateway_end()) mark_drop(asked);
  if (s->state != WORKS) return;
  listen_no_more(s);
  if (s->note == WAITING) mark_drop(s);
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
  if (s->note) { wsprintfW(to, L"%s", s->note); return; }
  switch (s->state) {
    case UNTRIED: wsprintfW(to, L"Not asked yet"); break;
    case WORKS: wsprintfW(to, L"Works"); break;
    case ABSENT: wsprintfW(to, L"This unit does not have it"); break;
    case SKIPPED: wsprintfW(to, L"Left out: the app ended while asking it"); break;
    case ODD: wsprintfW(to, L"%d bytes, not %d: raw only", s->bytes, s->known); break;
  }
}
