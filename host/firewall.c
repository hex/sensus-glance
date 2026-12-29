/* SPDX-License-Identifier: MIT */
#include "firewall.h"
#include "log.h"

/* The CE SDK has no fwpmtypes.h. These are the 32-bit version 0 layouts. */
typedef struct { DWORD a; WORD b, c; BYTE tail[8]; } Guid;
typedef struct { const wchar_t *name, *description; } Display;
typedef struct { DWORD size; BYTE *data; } Blob;
typedef unsigned long long Weight;
typedef struct {
  DWORD type;
  union { BYTE byte; WORD word; Weight *weight; Blob *blob; };
} Value;

typedef struct {
  Guid key;
  Display display;
  DWORD flags, timeout, pid;
  void *sid, *username;
  BOOL kernel;
} Session;

typedef struct {
  Guid key;
  Display display;
  WORD flags;
  Guid *provider;
  Blob data;
  WORD weight;
} Sublayer;

typedef struct { Guid field; DWORD match; Value value; } Condition;
typedef struct {
  Guid key;
  Display display;
  DWORD flags;
  Guid *provider;
  Blob data;
  Guid layer, sublayer;
  Value weight;
  DWORD count;
  Condition *conditions;
  DWORD action;
  Guid action_key;
  union { Weight raw; Guid key; } context;
  Guid *reserved;
  Weight id;
  Value effective;
} Filter;

_Static_assert(sizeof(Session) == 48 && sizeof(Sublayer) == 44, "CE session and sublayer");
_Static_assert(sizeof(Condition) == 28 && sizeof(Filter) == 152, "CE filter");
_Static_assert(__builtin_offsetof(Filter, weight) == 72 && __builtin_offsetof(Filter, action) == 88 &&
               __builtin_offsetof(Filter, id) == 136, "CE filter fields");

static const Guid weather = { 0x5ef07ae5, 0x2a88, 0x4bd5, { 0x93,0x24,0x67,0x3c,0x63,0x18,0x44,0x9a } };
static const Guid connect_v4 = { 0xc38d57d1, 0x05a7, 0x4c33, { 0x90,0x4f,0x7f,0xbc,0xee,0xe6,0x0e,0x82 } };
static const Guid protocol = { 0x3971ef2b, 0x623e, 0x4f9a, { 0x8c,0xb1,0x6e,0x79,0xb8,0x06,0xb9,0xa7 } };
static const Guid remote_port = { 0xc35a604d, 0xd22b, 0x4e1a, { 0x91,0xb4,0x68,0xf6,0x74,0xee,0x67,0x4b } };
static const Guid app_id = { 0xd78e1e87, 0x8644, 0x4ea5, { 0x94,0x37,0xd8,0x09,0xec,0xef,0xc9,0x71 } };

enum { DYNAMIC = 1, CLEAR_ACTION_RIGHT = 8, PERMIT = 0x1002, EQUAL = 0 };
enum { UINT8_VALUE = 1, UINT16_VALUE = 2, UINT64_VALUE = 4, BLOB_VALUE = 12 };
static struct {
  DWORD (*identify)(const wchar_t *, Blob **);
  void (*free)(void **);
  DWORD (*open)(const wchar_t *, DWORD, void *, const Session *, HANDLE *);
  DWORD (*add)(HANDLE, const Sublayer *, void *);
  DWORD (*filter)(HANDLE, const Filter *, void *, Weight *);
  DWORD (*close)(HANDLE);
} api;
static HANDLE dll, engine;
static int complete;

static const wchar_t *load(void)
{
#define NEED(field, name) if (!(api.field = GetProcAddressW(dll, L##name))) return L##name
  NEED(identify, "FwpmGetAppIdFromFileName0");
  NEED(free, "FwpmFreeMemory0");
  NEED(open, "FwpmEngineOpen0");
  NEED(add, "FwpmSubLayerAdd0");
  NEED(filter, "FwpmFilterAdd0");
  NEED(close, "FwpmEngineClose0");
#undef NEED
  return 0;
}

static DWORD allow(Blob *app, BYTE transport, WORD port)
{
  Condition conditions[] = {
    { protocol, EQUAL, { UINT8_VALUE, { .byte = transport } } },
    { remote_port, EQUAL, { UINT16_VALUE, { .word = port } } },
    { app_id, EQUAL, { BLOB_VALUE, { .blob = app } } }
  };
  Weight highest = ~0ULL;
  Filter rule = {
    .display.name = L"Car Data weather", .flags = CLEAR_ACTION_RIGHT,
    .layer = connect_v4, .sublayer = weather, .weight = { UINT64_VALUE, { .weight = &highest } },
    .count = 3, .conditions = conditions, .action = PERMIT
  };
  return api.filter(engine, &rule, 0, 0);
}

/* Both filters belong to this session. Never borrow an existing sublayer. */
static FirewallAnswer install(Blob *app)
{
  Session session = { .flags = DYNAMIC };
  HANDLE opened = 0;
  DWORD raw = api.open(0, 10, 0, &session, &opened);
  if (raw || !opened) return (FirewallAnswer){ FIREWALL_REFUSED, L"session", raw };
  engine = opened;
  Sublayer layer = { .key = weather, .display.name = L"Car Data weather", .weight = 0xffff };
  raw = api.add(engine, &layer, 0);
  if (raw) return (FirewallAnswer){ FIREWALL_REFUSED, L"sublayer", raw };
  raw = allow(app, 6, 443);
  if (raw) return (FirewallAnswer){ FIREWALL_REFUSED, L"TCP 443", raw };
  raw = allow(app, 17, 53);
  if (raw) return (FirewallAnswer){ FIREWALL_REFUSED, L"UDP 53", raw };
  complete = 1;
  return (FirewallAnswer){ FIREWALL_OPEN, L"", 0 };
}

static FirewallAnswer identify(void)
{
  /* Leave room to distinguish a complete MAX_PATH name from a clipped one. */
  enum { CAPACITY = 261 };
  wchar_t path[CAPACITY] = { 0 };
  DWORD n = GetModuleFileNameW(0, path, CAPACITY);
  if (!n || n >= CAPACITY - 1 || !path[0] || path[n])
    return (FirewallAnswer){ FIREWALL_REFUSED, L"program", n ? 122 : GetLastError() };
  for (DWORD i = 0; i < n; i++)
    if (!path[i]) return (FirewallAnswer){ FIREWALL_REFUSED, L"program", 13 };
  Blob *app = 0;
  DWORD raw = api.identify(path, &app);
  FirewallAnswer result = { FIREWALL_REFUSED, L"app id", raw };
  if (!raw && app && app->size && app->data) result = install(app);
  if (app) {
    void *memory = app;
    api.free(&memory);
  }
  return result;
}

void firewall_close(void)
{
  complete = 0;
  if (engine) {
    DWORD raw = api.close(engine);
    if (raw) {
      /* Keep the handle for a later close. No new session while this one remains. */
      ihu_log(L"[weather] firewall close: %u", raw);
      return;
    }
    engine = 0;
  }
  if (dll && !FreeLibrary(dll)) {
    ihu_log(L"[weather] firewall library: %u", GetLastError());
    return;
  }
  dll = 0;
}

FirewallAnswer firewall_open(void)
{
  if (complete) return (FirewallAnswer){ FIREWALL_OPEN, L"", 0 };
  if (dll) return (FirewallAnswer){ FIREWALL_REFUSED, L"cleanup", 0 };
  dll = LoadLibraryW(L"fwpuclnt.dll");
  if (!dll) return (FirewallAnswer){ FIREWALL_UNAVAILABLE, L"library", GetLastError() };
  const wchar_t *missing = load();
  FirewallAnswer result = missing ? (FirewallAnswer){ FIREWALL_UNAVAILABLE, missing, GetLastError() } : identify();
  if (result.state != FIREWALL_OPEN) firewall_close();
  return result;
}
