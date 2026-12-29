/* SPDX-License-Identifier: MIT */
#include "weather_answer.h"
#include "clock.h"
#include <bearssl.h>
#ifndef WEATHER_ROOTS
#define WEATHER_ROOTS "weather_roots.h"
#endif
#include WEATHER_ROOTS

#define HOST "api.open-meteo.com"
enum { DENIED = 10013, WOULD_BLOCK = 10035, TIMED_OUT = 10060, BAD_DATA = 13, CANCELLED = 995 };
enum { CONNECT_MS = 10000, TOTAL_MS = 15000, SLICE_MS = 40 };
typedef struct { char *name, **aliases; short family, length; BYTE **addresses; } Host;
typedef struct { unsigned count, fd; } OneSocket;
typedef struct { long seconds, micros; } Interval;
_Static_assert(sizeof(OneSocket) == 8 && sizeof(Interval) == 8, "CE Winsock ABI");

typedef struct {
  Host *(*lookup)(const char *);
  int (*startup)(WORD, void *);
  int (*cleanup)(void);
  int (*error)(void);
  unsigned (*socket)(int, int, int);
  int (*close)(unsigned);
  int (*ioctl)(unsigned, DWORD, DWORD *);
  int (*connect)(unsigned, const void *, int);
  int (*select)(int, OneSocket *, OneSocket *, OneSocket *, const Interval *);
  int (*option)(unsigned, int, int, void *, int *);
  int (*send)(unsigned, const BYTE *, int, int);
  int (*recv)(unsigned, BYTE *, int, int);
} Winsock;

static HANDLE worker;
static int stop, pending;
static WeatherAnswer answer;
static Winsock net;
static unsigned fd;
static DWORD deadline;

static int load(HANDLE dll)
{
#define NEED(field, name) if (!(net.field = GetProcAddressW(dll, L##name))) return 0
  NEED(lookup, "gethostbyname");
  NEED(startup, "WSAStartup");
  NEED(cleanup, "WSACleanup");
  NEED(error, "WSAGetLastError");
  NEED(socket, "socket");
  NEED(close, "closesocket");
  NEED(ioctl, "ioctlsocket");
  NEED(connect, "connect");
  NEED(select, "select");
  NEED(option, "getsockopt");
  NEED(send, "send");
  NEED(recv, "recv");
#undef NEED
  return 1;
}

static HANDLE library;
static int owners, resolving;
static unsigned lookup_error;
static BYTE address[16] __attribute__((aligned(4))) = { 2, 0, 1, 187 };
static br_ssl_client_context client;
static br_x509_minimal_context verifier;
static BYTE records[BR_SSL_BUFSIZE_BIDI], response[WEATHER_LIMIT];
static char request[320];

static int failed(unsigned error)
{
  answer.error = error;
  if (error == DENIED) answer.state = WEATHER_BLOCKED;
  return 0;
}

static int stopped(void) { return __atomic_load_n(&stop, __ATOMIC_ACQUIRE); }

static int remaining(void)
{
  int left = (int)(deadline - GetTickCount());
  if (stopped()) return failed(CANCELLED);
  if (left <= 0) return failed(TIMED_OUT);
  return left;
}

/* CE's lookup may block. The last of the two threads releases Winsock.
 * No further request can reuse it until the resolver has returned. */
static void release(void)
{
  if (__atomic_sub_fetch(&owners, 1, __ATOMIC_ACQ_REL)) return;
  net.cleanup();
  FreeLibrary(library);
}

static DWORD lookup(void *unused)
{
  (void)unused;
  Host *h = net.lookup(HOST);
  if (!h) lookup_error = net.error();
  else if (h->family != 2 || h->length != 4 || !h->addresses || !h->addresses[0]) lookup_error = 11001;
  else {
    memcpy(address + 4, h->addresses[0], 4);
    lookup_error = 0;
  }
  release();
  __atomic_store_n(&resolving, 0, __ATOMIC_RELEASE);
  return 0;
}

static int resolve(void)
{
  __atomic_store_n(&owners, 2, __ATOMIC_RELEASE);
  __atomic_store_n(&resolving, 1, __ATOMIC_RELEASE);
  HANDLE resolver = CreateThread(0, 0, lookup, 0, 0, 0);
  if (!resolver) {
    unsigned error = GetLastError();
    __atomic_store_n(&resolving, 0, __ATOMIC_RELEASE);
    release();
    return failed(error);
  }
  DWORD result = WAIT_TIMEOUT;
  while (result == WAIT_TIMEOUT) {
    int left = remaining();
    if (!left) break;
    result = WaitForSingleObject(resolver, left < SLICE_MS ? left : SLICE_MS);
    if (result != WAIT_OBJECT_0 && result != WAIT_TIMEOUT) failed(GetLastError());
  }
  CloseHandle(resolver);
  if (result != WAIT_OBJECT_0) return 0;
  if (!lookup_error) return 1;
  answer.state = WEATHER_NAME_NOT_FOUND;
  return failed(lookup_error);
}

enum Direction { CONNECTING, READING, WRITING };

/* A fragment never buys another timeout. */
static int ready(enum Direction way)
{
  for (;;) {
    int left = remaining();
    if (!left) return 0;
    Interval wait = { 0, (left < SLICE_MS ? left : SLICE_MS) * 1000 };
    OneSocket io = { 1, fd }, except = io;
    int n = net.select(0, way == READING ? &io : 0, way != READING ? &io : 0, way == CONNECTING ? &except : 0, &wait);
    if (n < 0) return failed(net.error());
    if (!n) continue;
    if (way == CONNECTING && except.count) {
      int error = 0, bytes = sizeof error;
      if (net.option(fd, 0xffff, 0x1007, &error, &bytes)) return failed(net.error());
      return failed(error ? error : BAD_DATA);
    }
    return remaining() > 0;
  }
}

static int reach(void)
{
  DWORD on = 1;
  if (net.ioctl(fd, 0x8004667e, &on)) return failed(net.error());
  if (!remaining()) return 0;
  if (!net.connect(fd, address, sizeof address)) return 1;
  int error = net.error();
  return error == WOULD_BLOCK ? ready(CONNECTING) : failed(error);
}

static void wipe(void *data, unsigned n)
{
  volatile BYTE *p = data;
  while (n--) *p++ = 0;
}

static int set_time(Clock c)
{
  static const int lengths[] = {31,28,31,30,31,30,31,31,30,31,30,31};
  if (c.year < 1970 || c.year > 9999 || !c.month || c.month > 12 ||
      !c.day || c.hour > 23 || c.minute > 59 || c.second > 59) return 0;
  int y = c.year - 1;
  unsigned days = 366 + 365 * y + y / 4 - y / 100 + y / 400;
  int leap = c.year % 4 == 0 && (c.year % 100 != 0 || c.year % 400 == 0);
  for (int month = 1; month <= c.month; month++) {
    int n = lengths[month - 1] + (month == 2 && leap);
    if (month < c.month) days += n;
    else if (c.day > n) return 0;
  }
  br_x509_minimal_set_time(&verifier, days + c.day - 1, c.hour * 3600 + c.minute * 60 + c.second);
  return 1;
}

static int prepare(void)
{
  static const uint16_t suites[] = {
    BR_TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256, BR_TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
  };
  static const br_hash_class *const hashes[] = { &br_sha256_vtable, &br_sha384_vtable, &br_sha512_vtable };
  br_ssl_engine_context *e = &client.eng;
  br_ssl_client_zero(&client);
  br_ssl_engine_set_versions(e, BR_TLS12, BR_TLS12);
  br_ssl_engine_set_all_flags(e, BR_OPT_NO_RENEGOTIATION);
  br_ssl_engine_set_suites(e, suites, sizeof suites / sizeof suites[0]);
  br_x509_minimal_init(&verifier, &br_sha256_vtable, roots, sizeof roots / sizeof roots[0]);
  if (!set_time(clock_now())) return failed(BR_ERR_X509_TIME_UNKNOWN);
  for (unsigned i = 0; i < sizeof hashes / sizeof hashes[0]; i++) {
    br_ssl_engine_set_hash(e, br_sha256_ID + i, hashes[i]);
    br_x509_minimal_set_hash(&verifier, br_sha256_ID + i, hashes[i]);
  }
  br_ssl_engine_set_ec(e, &br_ec_all_m31);
  br_ssl_engine_set_ecdsa(e, br_ecdsa_i31_vrfy_asn1);
  br_ssl_engine_set_rsavrfy(e, br_rsa_i31_pkcs1_vrfy);
  br_x509_minimal_set_ecdsa(&verifier, &br_ec_all_m31, br_ecdsa_i31_vrfy_asn1);
  br_x509_minimal_set_rsa(&verifier, br_rsa_i31_pkcs1_vrfy);
  br_ssl_engine_set_x509(e, &verifier.vtable);
  br_ssl_engine_set_prf_sha256(e, br_tls12_sha256_prf);
  br_ssl_engine_set_aes_ctr(e, &br_aes_ct_ctr_vtable);
  br_ssl_engine_set_ghash(e, br_ghash_ctmul32);
  br_ssl_engine_set_gcm(e, &br_sslrec_in_gcm_vtable, &br_sslrec_out_gcm_vtable);
  br_ssl_engine_set_buffer(e, records, sizeof records, 1);

  BYTE seed[32];
  HANDLE core = LoadLibraryW(L"coredll.dll");
  BOOL (*random)(DWORD, BYTE *) = core ? GetProcAddressW(core, L"CeGenRandom") : 0;
  int ok = random && random(sizeof seed, seed);
  if (core) FreeLibrary(core);
  if (ok) br_ssl_engine_inject_entropy(e, seed, sizeof seed);
  wipe(seed, sizeof seed);
  if (!ok) return failed(BR_ERR_NO_RANDOM);
  return br_ssl_client_reset(&client, HOST, 0) || failed(br_ssl_engine_last_error(e));
}

static void exchange(void)
{
  br_ssl_engine_context *e = &client.eng;
  unsigned sent = 0, bytes = 0, length = strlen(request);
  answer.state = WEATHER_TLS_REFUSED;
  while (remaining()) {
    unsigned state = br_ssl_engine_current_state(e);
    size_t n;
    if (state & BR_SSL_CLOSED) {
      unsigned error = br_ssl_engine_last_error(e);
      if (error) { answer.state = WEATHER_TLS_REFUSED; failed(error); }
      return;
    }
    if (state & BR_SSL_RECVAPP) {
      BYTE *p = br_ssl_engine_recvapp_buf(e, &n);
      answer.state = WEATHER_NOT_UNDERSTOOD;
      if (sent != length) return;
      if (n > WEATHER_LIMIT - bytes) {
        /* Keep the status even if the first TLS record is already too big. */
        if (!bytes) {
          WeatherAnswer header = { 0 };
          weather_http(p, WEATHER_LIMIT, &header);
          answer.status = header.status;
        }
        return;
      }
      memcpy(response + bytes, p, n);
      bytes += n;
      br_ssl_engine_recvapp_ack(e, n);
      if (weather_http(response, bytes, &answer) || bytes == WEATHER_LIMIT) return;
    } else if (state & BR_SSL_SENDREC) {
      BYTE *p = br_ssl_engine_sendrec_buf(e, &n);
      if (!ready(WRITING)) return;
      int done = net.send(fd, p, n, 0);
      if (done <= 0) {
        unsigned error = done ? net.error() : 10054;
        if (error == WOULD_BLOCK) continue;
        failed(error);
        return;
      }
      br_ssl_engine_sendrec_ack(e, done);
    } else if ((state & BR_SSL_SENDAPP) && sent < length) {
      BYTE *p = br_ssl_engine_sendapp_buf(e, &n);
      if (n > length - sent) n = length - sent;
      memcpy(p, request + sent, n);
      sent += n;
      br_ssl_engine_sendapp_ack(e, n);
      br_ssl_engine_flush(e, 0);
      if (sent == length) {
        wipe(request, sizeof request);
        answer.state = WEATHER_NOT_UNDERSTOOD;
      }
    } else if (state & BR_SSL_RECVREC) {
      BYTE *p = br_ssl_engine_recvrec_buf(e, &n);
      if (!ready(READING)) return;
      int done = net.recv(fd, p, n, 0);
      if (done <= 0) {
        unsigned error = done ? net.error() : 10054;
        if (error == WOULD_BLOCK) continue;
        failed(error);
        return;
      }
      br_ssl_engine_recvrec_ack(e, done);
    } else {
      failed(BAD_DATA);
      return;
    }
  }
}

static void run(DWORD start)
{
  DWORD info[128];
  answer.state = WEATHER_TLS_REFUSED;
  if (!prepare()) return;
  answer.state = WEATHER_NO_NETWORK;
  library = LoadLibraryW(L"ws2.dll");
  if (!library || !load(library)) {
    failed(GetLastError());
    if (library) FreeLibrary(library);
    return;
  }
  int error = net.startup(0x0202, info);
  if (error) {
    failed(error);
    FreeLibrary(library);
    return;
  }
  answer.state = WEATHER_NOT_REACHED;
  deadline = start + CONNECT_MS;
  if (resolve() && remaining()) {
    fd = net.socket(2, 1, 6);
    if (fd == (unsigned)-1) failed(net.error());
    else {
      if (reach() && remaining()) {
        deadline = start + TOTAL_MS;
        exchange();
      }
      if (net.close(fd) && !answer.error) answer.error = net.error();
    }
  }
  release();
}

static DWORD check(void *unused)
{
  (void)unused;
  DWORD start = GetTickCount();
  if (!stopped()) run(start);
  wipe(request, sizeof request);
  wipe(response, sizeof response);
  wipe(records, sizeof records);
  wipe(&client, sizeof client);
  wipe(&verifier, sizeof verifier);
  answer.ms = GetTickCount() - start;
  return 0;
}

static char *coordinate(char *p, int tenths)
{
  if (tenths < 0) { *p++ = '-'; tenths = -tenths; }
  if (tenths >= 1000) *p++ = '0' + tenths / 1000;
  if (tenths >= 100) *p++ = '0' + tenths / 100 % 10;
  *p++ = '0' + tenths / 10 % 10;
  *p++ = '.';
  *p++ = '0' + tenths % 10;
  return p;
}

int weather_ask(int latitude_tenths, int longitude_tenths)
{
  static const char prefix[] = "GET /v1/forecast?latitude=";
  static const char middle[] = "&longitude=";
  static const char suffix[] = "&current=temperature_2m,weather_code,cloud_cover&daily=sunrise,sunset"
    "&timeformat=unixtime&timezone=GMT&forecast_days=2 HTTP/1.1\r\nHost: " HOST
    "\r\nAccept: application/json\r\nConnection: close\r\n\r\n";
  _Static_assert(sizeof prefix + sizeof middle + sizeof suffix + 12 <= sizeof request, "GET fits");
  if (worker || pending || latitude_tenths < -900 || latitude_tenths > 900 ||
      longitude_tenths < -1800 || longitude_tenths > 1800 ||
      __atomic_load_n(&resolving, __ATOMIC_ACQUIRE)) return 0;
  memcpy(request, prefix, sizeof prefix - 1);
  char *p = coordinate(request + sizeof prefix - 1, latitude_tenths);
  memcpy(p, middle, sizeof middle - 1);
  p = coordinate(p + sizeof middle - 1, longitude_tenths);
  memcpy(p, suffix, sizeof suffix);
  answer = (WeatherAnswer){ .state = WEATHER_NO_NETWORK };
  pending = 1;
  __atomic_store_n(&stop, 0, __ATOMIC_RELEASE);
  worker = CreateThread(0, 0, check, 0, 0, 0);
  if (!worker) {
    answer.error = GetLastError();
    wipe(request, sizeof request);
  }
  return 1;
}

static int finished(DWORD ms)
{
  if (!worker) return 1;
  if (WaitForSingleObject(worker, ms) != WAIT_OBJECT_0) return 0;
  if (!CloseHandle(worker) && !answer.error) answer.error = GetLastError();
  worker = 0;
  return 1;
}

int weather_answer(WeatherAnswer *to)
{
  if (!pending || !finished(0)) return 0;
  *to = answer;
  pending = 0;
  return 1;
}

int weather_end(void)
{
  __atomic_store_n(&stop, 1, __ATOMIC_RELEASE);
  if (!finished(480)) return 0;
  pending = 0;
  return 1;
}
