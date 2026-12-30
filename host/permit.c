/* SPDX-License-Identifier: MIT */
#include "permit.h"
#include "log.h"

typedef struct { const char *text; unsigned length; } String;
#define TEXT(s) { s, sizeof s - 1 }
/* The only addresses that the app can name to the unit. */
static const String addresses[] = {
  [PERMIT_WEATHER] = TEXT("https://api.open-meteo.com:443/"),
  [PERMIT_PICTURES] = TEXT("https://raw.githubusercontent.com:443/"),
};
#undef TEXT
static const String empty = { "", 0 };

static struct {
  void *(*instance)(void);
  int (*on)(void *, void *, unsigned short);
  int (*connect)(void *, const String *, unsigned short, int, const String *);
  int (*control)(void *, int);
  int (*off)(void *);
} stream;

static int load(HANDLE dll)
{
#define NEED(field, name) if (!(stream.field = GetProcAddressW(dll, L##name))) return 0
  NEED(instance, "?GetInstance@QVICIFStreamCore@@SAPAV1@XZ");
  NEED(on, "?SetOnEventCallback@QVICIFStreamCore@@QAA_NPAVAbstractQVICIFStreamCoreCallback@@G@Z");
  NEED(connect, "?RequestStreamConnection@QVICIFStreamCore@@QBA?AW4QVICIF_RES_TYPE@1@UQVICIF_Common_String@@GW4QVICIF_STREAM_TYPE@1@0@Z");
  NEED(control, "?RequestStreamControl@QVICIFStreamCore@@QBA?AW4QVICIF_RES_TYPE@1@W4QVICIF_CONTROL_TYPE@1@@Z");
  NEED(off, "?SetOffEventCallback@QVICIFStreamCore@@QAA_NXZ");
#undef NEED
  return 1;
}

enum { OPEN, WRITING, READY, CLOSED, WAIT_MS = 2000 };
typedef struct {
  void *const *table;
  int phase, status;
  DWORD at;
} Listener;

static void nothing(void) {}

static void event(Listener *self, int status, const void *data, unsigned bytes)
{
  (void)data;
  (void)bytes;
  int expected = OPEN;
  if (!__atomic_compare_exchange_n(&self->phase, &expected, WRITING, 0, __ATOMIC_ACQUIRE, __ATOMIC_RELAXED)) return;
  self->at = GetTickCount();
  self->status = status;
  __atomic_store_n(&self->phase, READY, __ATOMIC_RELEASE);
}

#define N nothing
static void *const table[24] = { N, N, event, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N };
#undef N

static HANDLE dll;
static void *unit;
static Listener *listener;
static DWORD began;
static int started;
static PermitAnswer answer;

static void release(void)
{
  if (listener) {
    int expected = OPEN;
    __atomic_compare_exchange_n(&listener->phase, &expected, CLOSED, 0, __ATOMIC_RELAXED, __ATOMIC_RELAXED);
    if (started) {
      int raw = stream.control(unit, 1);
      if (raw != 1) ihu_log(L"[permit] stop: %d", raw);
    }
    if (!(stream.off(unit) & 0xff)) ihu_log(L"[permit] callback removal refused");
    /* An event may already be on another thread. Never reuse its object. */
    listener = 0;
    started = 0;
  }
  if (dll) {
    if (!FreeLibrary(dll)) ihu_log(L"[permit] FreeLibrary: %u", GetLastError());
    dll = 0;
  }
}

void permit_ask(PermitAddress which)
{
  if (dll) return;
  answer = (PermitAnswer){ PERMIT_UNAVAILABLE, 0 };
  dll = LoadLibraryW(L"QtVictoriaIF.dll");
  if (!dll || !load(dll)) {
    answer.raw = (int)GetLastError();
    release();
    return;
  }
  unit = stream.instance();
  if (!unit) { release(); return; }

  /* One small, process-lifetime object per request: 16 bytes, one for each pack of pictures, and for the weather at most every five minutes. */
  Listener *next = ihu_alloc(sizeof *next);
  if (!next) { answer.raw = 8; release(); return; }
  next->table = table;
  next->phase = OPEN;
  if (!(stream.on(unit, next, 100) & 0xff)) {
    ihu_free(next);
    answer.state = PERMIT_BUSY;
    release();
    return;
  }
  listener = next;
  answer.raw = stream.connect(unit, &addresses[which], 1, 0, &empty);
  if (answer.raw == 1) answer.raw = stream.control(unit, 0);
  if (answer.raw != 1) {
    answer.state = PERMIT_REFUSED;
    release();
    return;
  }
  started = 1;
  began = GetTickCount();
  answer.state = PERMIT_WAITING;
}

PermitAnswer permit_state(void)
{
  if (answer.state != PERMIT_WAITING) return answer;
  int phase = __atomic_load_n(&listener->phase, __ATOMIC_ACQUIRE);
  if (phase == OPEN && GetTickCount() - began >= WAIT_MS) {
    if (__atomic_compare_exchange_n(&listener->phase, &phase, CLOSED, 0, __ATOMIC_ACQUIRE, __ATOMIC_ACQUIRE))
      answer.state = PERMIT_SILENT;
  }
  if (phase == READY) {
    /* A synchronous event can precede the return of start. */
    if ((int)(listener->at - began) >= WAIT_MS) answer.state = PERMIT_SILENT;
    else {
      answer.raw = listener->status;
      answer.state = answer.raw ? PERMIT_REFUSED : PERMIT_GIVEN;
    }
  }
  return answer;
}

void permit_end(void)
{
  release();
  answer = (PermitAnswer){ PERMIT_UNAVAILABLE, 0 };
}
