/* SPDX-License-Identifier: MIT
 * The car's values, one row of the table for each source of them. All of these functions only read.
 *
 * The unit's DLLs are its own business: a call may be missing, may write more than it did in the one unit where this was read, or may end the app.
 * So a source's first call in a run stands under a mark on the disk, data\asking-<name>, that goes when the call has come back; whoever finds a mark
 * of its own version at the start leaves that source out (ends_most: some only after two such ends in a row). Later calls have no mark: one of them that ends the app is asked again by the next run.
 * And a mark says when the app ended, not who ended it: the position's stands until its first call back, while the other sources are asked.
 * The weather's mark stands from before the unit is asked to let the first request out until that request is over, and again while the firewall is opened. That of the
 * packs goes with the first byte of an answer: a pack can take minutes, and a car that was switched off then has not failed. */
#include "sources.h"
#include "clock.h"
#include "decode.h"
#include "fetch.h"
#include "firewall.h"
#include "keep.h"
#include "life.h"
#include "log.h"
#include "mark.h"
#include "packs.h"
#include "permit.h"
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
static Told told;                                        /* by MOTION, below */
static struct { unsigned time; DWORD came; } satellites;                /* the time in the last position, UTC since 1970: the unit's clock may be set to another zone */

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

static void listen_no_more(const Source *s) { ((int (*)(void *))s->needs[4].at)(((void *(*)(void))s->needs[0].at)()); }

/* The end of a turn of those that call back. Until the first call has come, the mark stands: it is there that they would end the app */
static int waits(Source *s, const wchar_t *note, DWORD began, void (*no_more)(const Source *))
{
  if (s->note == WAITING && note != WAITING) mark_drop(s->name);
  s->note = note;
  if (note != WAITING || GetTickCount() - began < WAIT_MS) return 0;
  no_more(s);                                            /* a first call back with no mark on the disk could end the app in every run */
  mark_drop(s->name);
  s->note = NOTHING;
  return -1;
}

/* What a run has found of the car's own numbers (MOTION, below) is in data\told for the next: the version, and a yes or a no each for whether it has said another number than 0, and whether it fits.
 * Like a mark it says nothing to another version, and it never has the speed, the way or the heading */
enum { VERSION_MOST = 32 };
typedef struct { char version[VERSION_MOST]; BYTE moved, fits; } Kept;
static struct { Kept disk; int read; } kept;             /* disk: what data\told says, as far as it is this version's */

static Kept kept_now(void)
{
  Kept k = { .moved = told.moved != 0, .fits = told.believed != 0 };
  const wchar_t *v = tile_version();
  for (int i = 0; v[i] && i < VERSION_MOST; i++) k.version[i] = (char)v[i];
  return k;
}

/* With its first number of a run, and not before: until then nothing of it may count */
static void kept_read(void)
{
  Kept mine = kept_now(), there;
  kept.read = 1;
  if (keep_read(L"told", &there, sizeof there) != sizeof there || memcmp(there.version, mine.version, VERSION_MOST) || there.moved > 1 || there.fits > 1) return;
  kept.disk = there;
  told.moved |= there.moved;
  told.believed = there.fits;
}

/* Only when one of the two is another than on the disk, and one try for each such change: a disk that refuses is not asked five times a second */
static void kept_write(void)
{
  Kept now = kept_now();
  if (now.moved == kept.disk.moved && now.fits == kept.disk.fits) return;
  kept.disk = now;
  if (!keep_write(L"told", &now, sizeof now)) ihu_log(L"[motion] what it has shown so far is not kept: error %u", GetLastError());
}

/* How its way compares with the position's, once the way is long enough to tell, and once more if it fits only later. A percentage tells neither way */
static void way_says(void)
{
  static int said;                                       /* 1: that it does not fit, 2: that it does */
  Fit f = told_fit(&told);
  int fits = f.length && f.direction;
  if (!f.known || said > fits) return;
  said = 1 + fits;
  ihu_log(L"[motion] Its way is %d %% of the position's%s", f.percent, fits ? L"" : f.length ? L", but its direction is another" : L": no fit");
}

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
    if (motion_add(&motion, p, GetTickCount())) { told_weigh(&told, &motion, GetTickCount()); way_says(); kept_write(); }
    Clock c = { .year = 2000 + fix.year, .month = fix.month, .day = fix.day, .hour = fix.hour, .minute = fix.minute, .second = fix.second };
    satellites.time = clock_count(&c);
    satellites.came = GetTickCount();
  }
  const wchar_t *note = s->note;
  if (note != COMES && fresh) note = there ? COMES : EMPTY;
  return waits(s, note, began, listen_no_more);
}

/* ---- MOTION: QVICIFCarStat of QtVictoriaIF.dll. It is asked once as well, and then calls back about twice a second. That and its functions were read in the code of an
 * IHU 3.2 by Enzo-Amorim/sensus-apps, dash/host/car.c (MIT) ---- */

static const wchar_t FITS[] = L"It comes and fits the position", QUIET[] = L"Nothing of use for 3 s";
static struct { unsigned both; int fresh; } word;        /* from that thread to Qt's */

static void moves(void *self, int longitude, int latitude, unsigned both)
{
  (void)self; (void)longitude; (void)latitude;           /* the place comes with it, and is not kept: POSITION has it */
  __atomic_store_n(&word.both, both, __ATOMIC_RELAXED);
  __atomic_store_n(&word.fresh, 1, __ATOMIC_RELEASE);
}
#define N nothing
static void *const watcher_table[24] = { N, N, N, moves, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N };       /* as listener_table, and here it is the fourth */
#undef N
static struct { void *const *table; } watcher = { watcher_table };

static Function motion_needs[] = { { L"?GetInstance@QVICIFCarStat@@SAPAV1@XZ" }, { L"?Initialize@QVICIFCarStat@@QAAXXZ" },
                                   { L"?AddEventCallback@QVICIFCarStat@@QAA_NPBVAbstractQVICIFCarStatCallBack@@@Z" },
                                   { L"?RequestNotificationSetCarStat@QVICIFCarStat@@QBAXW4QVICIF_NOTIFICATION_SET@1@@Z" },
                                   { L"?DeleteEventCallback@QVICIFCarStat@@QAA_NPBVAbstractQVICIFCarStatCallBack@@@Z" }, { 0 } };

static void watch_no_more(const Source *s)
{
  void *unit = ((void *(*)(void))s->needs[0].at)();
  ((void (*)(void *, int))s->needs[3].at)(unit, 0);
  ((int (*)(void *, void *))s->needs[4].at)(unit, &watcher);
}

static int ask_motion(Source *s, int first)
{
  static DWORD began;
  const Function *f = s->needs;
  if (first) {
    void *unit = ((void *(*)(void))f[0].at)();
    if (!unit) return -1;
    ((void (*)(void *))f[1].at)(unit);
    if (!(((int (*)(void *, void *))f[2].at)(unit, &watcher) & 0xff)) { s->note = L"The unit refuses it"; return -1; }
    ((void (*)(void *, int))f[3].at)(unit, 1);
    s->note = WAITING;
    began = GetTickCount();
    return 0;
  }
  int fresh = __atomic_exchange_n(&word.fresh, 0, __ATOMIC_ACQUIRE);
  DWORD now = GetTickCount();
  if (fresh) told_add(&told, __atomic_load_n(&word.both, __ATOMIC_RELAXED), now);
  if (fresh && told_comes(&told, now)) {                 /* a number that a car can have */
    if (!kept.read) kept_read();
    kept_write();
  }
  return waits(s, s->note == WAITING && !fresh ? WAITING : told_counts(&told, now) ? FITS : told_comes(&told, now) ? COMES : QUIET, began, watch_no_more);
}

Speed source_speed(void) { return told_speed(&told, &motion, GetTickCount()); }
Heading source_heading(void) { return told_heading(&told, &motion, GetTickCount()); }

/* ---- the network, for WEATHER and PACKS: one request at a time, for permit.c has one listener. The steps are the same for both: the unit's leave, the request
 * on a thread of its own, and once in a run a rule in the unit's firewall, for whichever of the two needs it first ---- */

enum { FIREWALL_MS = 2000 /* until a rule is in force */, RETRY_S = 5 * 60 };
static const wchar_t ASKED_AGAIN[] = L"Asked again, nothing yet", ANSWERS[] = L"The server answers", NOT_ENDED[] = L"Not asked: the lookup before it has not ended", SHUT[] = L"Not asked: the page was shut";
typedef struct {
  PermitAddress address;
  int (*end)(void);                                      /* of a request that is under way; 0: it is still ending */
  enum { RESTS, DUE, LEAVE, OPENED, REQUEST, WITHDRAWN } step;      /* LEAVE: the unit has not said yet whether it lets the request out. OPENED: its firewall has a rule now, see opens. WITHDRAWN: the request does not go out, and its thread is ending */
  DWORD opened_at;
  unsigned rests_from, rests_for;                        /* seconds, by the unit's clock: its ticks may stand still while the car sleeps */
} Net;
static Net weather_net = { PERMIT_WEATHER, weather_end }, packs_net = { PERMIT_PICTURES, fetch_end };

static int rested(const Net *n) { return clock_seconds() - n->rests_from >= n->rests_for; }

static int rests(Source *s, Net *n, unsigned seconds, const wchar_t *says)
{
  permit_end();
  n->step = RESTS;
  n->rests_from = clock_seconds();
  n->rests_for = seconds;
  if (s->note == WAITING) mark_drop(s->name);
  s->note = says;
  return 0;
}

/* The steps before the request. 1: now it may go out. While one pack comes after the other (ANSWERS) the log has no line of them: see packs.c */
static int goes_out(Source *s, Net *n, int first)
{
  static const wchar_t *const SAID[] = { [PERMIT_UNAVAILABLE] = L"cannot be asked for", [PERMIT_BUSY] = L"another app is asking", [PERMIT_REFUSED] = L"refused", [PERMIT_GIVEN] = L"given", [PERMIT_SILENT] = L"no word in 2 s" };
  if (first || n->step == DUE) {
    if (s->note != ANSWERS) s->note = first ? WAITING : ASKED_AGAIN;
    permit_ask(n->address);
    n->step = LEAVE;
  } else if (n->step == LEAVE) {
    PermitAnswer leave = permit_state();
    if (leave.state == PERMIT_WAITING) return 0;
    if (s->note != ANSWERS) ihu_log(L"[%s] the unit's leave: %s, %d", s->name, SAID[leave.state], leave.raw);      /* without it too: only the connection shows what the unit does */
    return 1;
  }
  return n->step == OPENED && GetTickCount() - n->opened_at >= FIREWALL_MS;
}

/* The unit has refused the connection although it was asked for its leave: once in a run the app opens the firewall for itself. 1: the request is worth another try */
static int opens(Source *s, Net *n)
{
  static int tried;
  if (tried) return 0;
  tried = 1;
  if (s->note != WAITING && !mark_put(s->name, 0)) return 0;
  s->note = WAITING;
  FirewallAnswer f = firewall_open();
  if (f.state == FIREWALL_OPEN) ihu_log(L"[%s] the unit's firewall: open for this app", s->name);
  else ihu_log(L"[%s] the unit's firewall: %s, %s, %u", s->name, f.state == FIREWALL_REFUSED ? L"refused" : L"cannot be asked", f.step, f.raw);
  if (f.state != FIREWALL_OPEN) return 0;
  n->opened_at = GetTickCount();
  n->step = OPENED;
  return 1;
}

static void net_end(Source *s, Net *n)                   /* the app ends */
{
  if (n->step == RESTS || n->step == DUE) return;
  int over = n->end();
  permit_end();
  if (over && s->note == WAITING) mark_drop(s->name);
}

/* ---- WEATHER: weather.c's request to Open-Meteo. The place goes into the request in tenths of a degree, some ten kilometres, and nowhere else ---- */

enum { TENTH = 360000 /* of a degree, in the position's own unit */, EVERY_S = 30 * 60, OLD_S = 2 * 3600 };
static struct {
  int known;
  unsigned came;                                         /* when last came, by the unit's clock, which may be set to another zone than UTC */
  Weather last;
} weather;

static int tenths(int angle) { return (angle + (angle < 0 ? -TENTH : TENTH) / 2) / TENTH; }

static unsigned time_there(void) { return satellites.time + (GetTickCount() - satellites.came) / 1000; }

int source_moon(Moon *to)
{
  if (!satellites.time) return 0;                        /* so there is a place too */
  const Place *p = motion.at + motion.count - 1;
  *to = moon_at(time_there(), tenths(p->latitude), tenths(p->longitude));
  return 1;
}

Hour source_hour(void)
{
  if (!satellites.time) return HOUR_UNKNOWN;
  const Place *p = motion.at + motion.count - 1;
  return sun_hour(time_there(), tenths(p->latitude), tenths(p->longitude));
}

static void weather_says(const WeatherAnswer *a, wchar_t to[SAYS_TEXT])
{
  switch (a->state) {
    case WEATHER_NO_NETWORK: wsprintfW(to, L"No network, error %u", a->error); break;
    case WEATHER_NAME_NOT_FOUND: wsprintfW(to, L"api.open-meteo.com not found, error %u", a->error); break;
    case WEATHER_BLOCKED: wsprintfW(to, L"Blocked by the unit, error %u", a->error); break;
    case WEATHER_NOT_REACHED: wsprintfW(to, L"Not reached, error %u", a->error); break;
    case WEATHER_TLS_REFUSED: wsprintfW(to, L"No safe connection, error %u", a->error); break;
    case WEATHER_HTTP_ERROR: wsprintfW(to, L"Refused, status %d", a->status); break;
    case WEATHER_NOT_UNDERSTOOD: wsprintfW(to, L"Answer not understood, error %u", a->error); break;
    case WEATHER_ANSWERED: wsprintfW(to, L"Data by Open-Meteo.com, CC BY 4.0"); break;      /* its licence asks for these words */
  }
}

static int weather_request(Source *s)
{
  if (!tile_shown()) return rests(s, &weather_net, 0, SHUT);
  const Place *p = motion.at + motion.count - 1;
  if (!weather_ask(tenths(p->latitude), tenths(p->longitude))) return rests(s, &weather_net, RETRY_S, NOT_ENDED);
  weather_net.step = REQUEST;
  return 0;
}

static int ask_weather(Source *s, int first)
{
  static wchar_t says[SAYS_TEXT];
  WeatherAnswer a;
  if (goes_out(s, &weather_net, first)) return weather_request(s);
  if ((weather_net.step != REQUEST && weather_net.step != WITHDRAWN) || !weather_answer(&a)) return 0;
  if (weather_net.step == WITHDRAWN) return rests(s, &weather_net, 0, SHUT);      /* as one that was never asked: how its thread ended is no failure */
  ihu_log(L"[weather] state %d, error %u, status %d, %u ms", a.state, a.error, a.status, a.ms);
  if (a.state == WEATHER_BLOCKED && opens(s, &weather_net)) return 0;
  if (a.state == WEATHER_ANSWERED) { weather.known = 1; weather.last = a.weather; weather.came = clock_seconds(); }
  weather_says(&a, says);
  return rests(s, &weather_net, a.state == WEATHER_ANSWERED ? EVERY_S : RETRY_S, says);
}

/* The weather is asked for only while the page is on the screen, and a request takes seconds until it goes out: the lookup, the connection and TLS come first. One whose
 * text is with TLS already goes on, or a driver who switches apps would make the app ask more often than every 30 minutes */
void sources_hidden(void)
{
  if (weather_net.step == REQUEST && weather_withdraw()) weather_net.step = WITHDRAWN;
}

const Weather *source_weather(unsigned *now)
{
  unsigned passed = clock_seconds() - weather.came;      /* a clock that was set back makes it large */
  if (!weather.known || passed > OLD_S) return 0;
  *now = weather.last.time + passed;
  return &weather.last;
}

/* ---- PACKS: fetch.c's requests for the packs of pictures that are not on the disk yet, one after the other ---- */

enum { PACKS_LOOK_MS = 200, REFUSED_ROW = 3, ROOM_S = 10 /* from one look at a full disk to the next */ };
static const wchar_t ALL_THERE[] = L"All pictures are there", NO_ROOM[] = L"Not asked: too little room on the disk", ALL_REFUSED[] = L"The server refused the rest. Next try at the next start";
static struct {
  RoadName wanted, ahead;                                /* by the page: these come after the still pictures */
  int pack;                                              /* the one that is under way */
  BYTE refused[PACK_MOST];                               /* by the server: not asked for again in this run */
  int row;                                               /* how many it has refused one after the other */
} packs;

static void packs_says(const FetchAnswer *a, wchar_t to[SAYS_TEXT])
{
  switch (a->end) {
    case FETCH_THERE: break;                             /* ANSWERS */
    case FETCH_NOT_WRITTEN: wsprintfW(to, L"The disk does not take it, error %u", a->error); return;
    case FETCH_REFUSED: wsprintfW(to, a->status == 200 ? L"Refused: other bytes than expected" : L"Refused, status %d", a->status); return;
    case FETCH_FAILED: break;
  }
  switch (a->state) {
    case HTTPS_NO_NETWORK: wsprintfW(to, L"No network, error %u", a->error); break;
    case HTTPS_NAME_NOT_FOUND: wsprintfW(to, L"raw.githubusercontent.com not found, error %u", a->error); break;
    case HTTPS_BLOCKED: wsprintfW(to, L"Blocked by the unit, error %u", a->error); break;
    case HTTPS_NOT_REACHED: wsprintfW(to, L"Not reached, error %u", a->error); break;
    case HTTPS_TLS_REFUSED: wsprintfW(to, L"No safe connection, error %u", a->error); break;
    case HTTPS_BROKEN_OFF: case HTTPS_REFUSED: case HTTPS_DONE: wsprintfW(to, L"Broken off, error %u", a->error); break;
  }
}

static int packs_request(Source *s)
{
  packs.pack = packs_next(&packs.wanted, &packs.ahead, packs.refused);       /* since the leave was asked for, another road may be wanted */
  if (!packs_room(packs.pack)) return rests(s, &packs_net, 0, NO_ROOM);
  if (!pack_open(packs.pack, FROM_NETWORK)) {
    ihu_log(L"[packs] The disk takes no file: error %u", GetLastError());
    return rests(s, &packs_net, RETRY_S, L"Not asked: the disk takes no file");
  }
  if (!fetch_ask(packs.pack)) { pack_drop(); return rests(s, &packs_net, RETRY_S, NOT_ENDED); }
  packs_net.step = REQUEST;
  return 0;
}

static int ask_packs(Source *s, int first)
{
  static wchar_t says[SAYS_TEXT];
  FetchAnswer a;
  if (goes_out(s, &packs_net, first)) return packs_request(s);
  if (packs_net.step != REQUEST) return 0;
  if (s->note != ANSWERS && fetch_begun()) {
    if (s->note == WAITING) mark_drop(s->name);
    s->note = ANSWERS;
  }
  if (!fetch_answer(&a)) return 0;
  if (a.end == FETCH_THERE) { packs.row = 0; return rests(s, &packs_net, 0, ANSWERS); }
  ihu_log(L"[packs] state %d, error %u, status %d", a.state, a.error, a.status);
  if (a.state == HTTPS_BLOCKED && opens(s, &packs_net)) return 0;
  packs_says(&a, says);
  packs.refused[packs.pack] = a.end == FETCH_REFUSED;
  packs.row = a.end == FETCH_REFUSED ? packs.row + 1 : 0;
  if (packs.row % REFUSED_ROW) return rests(s, &packs_net, 0, says);
  return rests(s, &packs_net, RETRY_S, says);
}

/* Only the year leaves this function. Do not copy or change the pointer target, which may belong to the DLL. */
static BYTE model_year(HANDLE dll)
{
  const BYTE *(*current)(void *) = (void *)GetProcAddressW(dll, L"?GetVINCurrent@APS_UserDataSetting@@QAAPAUAPS_VINCURRENT@@XZ");
  void *(*make)(void *) = (void *)GetProcAddressW(dll, settings_needs[0].name);
  void (*drop)(void *) = (void *)GetProcAddressW(dll, settings_needs[1].name);
  if (!current || !make || !drop) return 0;
  memset(room, 0, sizeof room);
  make(room);
  const BYTE *vin = current(room);
  BYTE year = 0;
  if (vin) {
    static const char codes[] = "ABCDEFGHJKLMNPRSTVWXY"; /* 2010 onwards, I, O, Q and U omitted */
    for (int i = 0; codes[i]; i++)
      if (codes[i] == vin[9]) { year = 10 + i; break; }
  }
  drop(room);
  for (int i = 0; i < ROOM; i++) ((volatile BYTE *)room)[i] = 0;
  return year;
}

/* Another app found that a unit says 0 for the kind of its driver display until it knows it. So 0 is no kind here, and only what is missing is asked for again, a second later each time */
enum { PROFILE_ASKS = 4 };
static const wchar_t PARTIAL[] = L"Partial reading";
static int profile_asks;

#define CONFIG(name) L"?Get" L##name L"@APS_SharedMemoryCarConfigGetter@@QAAEXZ"
static int ask_profile(Source *s, int first)
{
  static const wchar_t *const names[MODEL_YEAR] = {
    CONFIG("VehicleType"), CONFIG("Engine"), CONFIG("PropulsionType"), CONFIG("Gearbox"), CONFIG("IHULevel"),
    CONFIG("RadioAmpAndSpeakerSystem"), CONFIG("SteeringWheelPosition"), CONFIG("CombinedInstrument"),
    CONFIG("HeadUpDisplay"), CONFIG("TelematicModule")
  };
  HANDLE dll = LoadLibraryW(L"AppSettingLib.dll");
  if (!dll) return -1;
  void *(*make)(void *) = (void *)GetProcAddressW(dll, L"??0APS_SystemSetting@@QAA@XZ");
  void (*drop)(void *) = (void *)GetProcAddressW(dll, L"??1APS_SystemSetting@@UAA@XZ");
  BYTE *known = s->raw + PROFILE_FIELDS;                 /* zero and 255 may themselves be codes */
  int there = 0, count = 0;
  profile_asks++;
  if (make && drop) {
    memset(room, 0, sizeof room);
    make(room);
    for (int i = 0; i < MODEL_YEAR; i++) {
      int (*read_code)(void *) = (void *)GetProcAddressW(dll, names[i]);
      if (!read_code) continue;
      there = 1;
      if (known[i]) continue;
      s->raw[i] = (BYTE)read_code(room);
      known[i] = i != INSTRUMENT || s->raw[i];
    }
    drop(room);
  }
  if (!known[MODEL_YEAR]) known[MODEL_YEAR] = (s->raw[MODEL_YEAR] = model_year(dll)) != 0;
  for (int i = 0; i < PROFILE_FIELDS; i++) count += known[i];
  if (!there && !count) return -1;
  s->note = count < PROFILE_FIELDS ? PARTIAL : 0;
  return 2 * PROFILE_FIELDS;
}
#undef CONFIG

/* ---- the table ---- */

static Source source[SOURCES] = {
  [LIVE] = { L"live", L"QtVictoriaIF.dll", live_needs, 1000, LIVE_BYTES, live_fields, ask_signals },
  [MORE] = { L"more", L"QtVictoriaIF.dll", more_needs, 1000, MORE_BYTES, more_fields, ask_signals },
  [SETTINGS] = { L"settings", L"AppSettingLib.dll", settings_needs, 2000, SETTINGS_BYTES, settings_fields, ask_settings },
  [PROFILE] = { L"profile", 0, 0, 1000, 2 * PROFILE_FIELDS, no_fields, ask_profile },
  [POSITION] = { L"position", L"QtVictoriaIF.dll", position_needs, 200, 0, no_fields, ask_position },
  [MOTION] = { L"motion", L"QtVictoriaIF.dll", motion_needs, 200, 0, no_fields, ask_motion },
  [WEATHER] = { L"weather", 0, 0, 100, 0, no_fields, ask_weather },
  [PACKS] = { L"packs", 0, 0, 100, 0, no_fields, ask_packs },
};

/* How many runs in a row must have ended under its mark, until it is left out. The position's stands for up to 30 s, the weather's for as long as a request takes and
 * that of the packs until one is answered: one such end may be the car that was switched off. MOTION's can stand for 30 s too, but without it nothing is missing: the position gives the same */
static int ends_most(const Source *s) { return s == source + POSITION || s == source + WEATHER || s == source + PACKS ? 2 : 1; }

/* What an untried source still waits for. The weather is begun by source_ask_weather and the packs by source_ask_packs, not by their turn. MOTION has nothing to be measured by until a position has come, and by
 * then the position's mark is gone: if MOTION ends the app, that is no strike against the position */
static int waits_for_more(const Source *s) { return s == source + WEATHER || s == source + PACKS || (s == source + MOTION && unit_car_calls() && source[POSITION].note != COMES); }

/* What the profile's row asks for does not change while the car runs */
static int profile_done(const Source *s) { return s->state == UNTRIED ? s->note != 0 : s->note != PARTIAL || profile_asks >= PROFILE_ASKS; }

/* ---- asking ---- */

static int found(Source *s)                              /* all that it needs is there */
{
  if (!s->dll) return 1;                                 /* permit.c and https.c look for their own, and so does ask_profile */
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
  if (!mark_put(s->name, mark_ends(s->name))) { s->note = L"Not asked: the disk takes no mark"; return ABSENT; }       /* once: every try writes to the disk */
  life_call(1);                                          /* to load the unit's library is one too */
  int n = found(s) ? ask(s, 1) : -1;
  life_call(0);
  if (s->note != WAITING) mark_drop(s->name);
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
    if (mark_ends(s->name) < ends_most(s)) continue;
    s->state = SKIPPED;
    source_says(s - source, says);
    ihu_log(L"[%s] %s", s->name, says);
  }
}

int sources_beat(void)
{
  static DWORD again;
  DWORD now = GetTickCount();
  if (now - again >= AGAIN_MS) { again = now; marks_again(); }
  for (Source *s = source; s < source + SOURCES; s++) {
    if (s == source + PROFILE && profile_done(s)) continue;
    if (s->state == ABSENT || s->state == SKIPPED || now - s->asked < s->every) continue;
    if (s->state == UNTRIED && waits_for_more(s)) continue;
    s->asked = now;
    return turn(s);                                      /* the others at the next beats: a slow call holds the page */
  }
  return 0;
}

void sources_ask_now(void)
{
  for (Source *s = source; s < source + SOURCES; s++) {
    if (s == source + PROFILE || (s->state != WORKS && s->state != ODD)) continue;
    s->asked = GetTickCount();
    turn(s);
  }
}

int sources_tried(void)
{
  if (!unit_car_calls()) return 1;
  for (Source *s = source; s < source + SOURCES; s++) {
    if (s == source + PACKS) continue;                   /* or its mark would hold up the weather and the pictures */
    if (s->note == WAITING && s != source + MOTION) return 0;       /* a unit that never calls back for MOTION holds nothing up. If it ends the app late, the next run asks it no more */
    if (s->state == UNTRIED && !waits_for_more(s)) return 0;
  }
  return 1;
}

/* Not while the lookup of a request that is over still runs, as after one that was withdrawn: weather.c would take no request, and the unit would be asked for its leave for nothing.
 * When that lookup returns it is due at once; if it never does, never, and the packs do not wait for it */
static int weather_due(void) { return source[WEATHER].state == WORKS && weather_net.step == RESTS && rested(&weather_net) && weather_idle(); }

int source_ask_weather(void)
{
  Source *s = source + WEATHER;
  if (!motion.count || !sources_tried() || packs_net.step != RESTS) return 0;
  if (s->state == UNTRIED) return turn(s);
  if (weather_due()) weather_net.step = DUE;
  return 0;
}

/* The weather goes before a pack, but only when it can begin: on_beat asks for it while the tile is on the screen, and a hidden app would wait for it without end */
static int weather_goes_first(void)
{
  if (weather_net.step != RESTS) return 1;
  int first = source[WEATHER].state == UNTRIED && motion.count;          /* the car has said where it is, and nobody has asked yet */
  return tile_shown() && (first || weather_due());
}

static int packs_note(Source *s, const wchar_t *note)    /* 1: another than before */
{
  if (s->note == note) return 0;
  s->note = note;
  if (note != ALL_THERE) ihu_log(L"[%s] %s", s->name, note);     /* that they are all there is for packs.c to say */
  return 1;
}

int source_ask_packs(const RoadName *wanted, const RoadName *ahead, int trial)
{
  static DWORD looked;
  Source *s = source + PACKS;
  packs.wanted = *wanted;
  packs.ahead = *ahead;
  if (packs_net.step != RESTS || GetTickCount() - looked < PACKS_LOOK_MS) return 0;
  looked = GetTickCount();
  if (packs_local(wanted, ahead)) return 0;
  if (packs_complete()) return packs_note(s, ALL_THERE);
  if (s->state != UNTRIED && s->state != WORKS) return 0;
  int next = packs_next(wanted, ahead, packs.refused);
  if (next < 0) return packs_note(s, ALL_REFUSED);
  if (!sources_tried() || weather_goes_first() || !rested(&packs_net)) return 0;
  if (s->state == UNTRIED && trial) return 0;
  if (!packs_room(next)) {                               /* last, for it asks the disk, and that holds the page */
    packs_net.rests_from = clock_seconds();
    packs_net.rests_for = ROOM_S;
    return packs_note(s, NO_ROOM);
  }
  if (s->state == WORKS) packs_net.step = DUE;
  else return turn(s);
  return 0;
}

static void hears_no_more(Source *s, void (*no_more)(const Source *))
{
  if (s->state != WORKS) return;
  no_more(s);
  if (s->note == WAITING) mark_drop(s->name);
}

void sources_end(void)
{
  marks_again();
  life_call(1);                                          /* until the end of the app: whichever of these does not come back */
  net_end(source + WEATHER, &weather_net);
  net_end(source + PACKS, &packs_net);
  firewall_close();
  hears_no_more(source + POSITION, listen_no_more);
  hears_no_more(source + MOTION, watch_no_more);
}

/* ---- telling ---- */

const BYTE *source_block(SourceId id) { return source[id].state == WORKS ? source[id].raw : 0; }

int source_profile(ProfileField field)
{
  const BYTE *data = source_block(PROFILE);
  if (!data || !data[PROFILE_FIELDS + field]) return -1;
  return data[field] + (field == MODEL_YEAR ? 2000 : 0);
}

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
