/* SPDX-License-Identifier: MIT */
#include "https.h"
#include "clock.h"
#ifndef WEATHER_ROOTS
#define WEATHER_ROOTS "weather_roots.h"
#endif
#include WEATHER_ROOTS

enum { DENIED = 10013, WOULD_BLOCK = 10035, TIMED_OUT = 10060, BAD_DATA = 13, CANCELLED = 995 };
enum { SLICE_MS = 40 };
struct Host { char *name, **aliases; short family, length; BYTE **addresses; };
struct OneSocket { unsigned count, fd; };
struct Interval { long seconds, micros; };
_Static_assert(sizeof(OneSocket) == 8 && sizeof(Interval) == 8, "CE Winsock ABI");

static int load(Winsock *net, HANDLE dll)
{
#define NEED(field, name) if (!(net->field = GetProcAddressW(dll, L##name))) return 0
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

static int failed(Https *h, unsigned error)
{
  h->answer.error = error;
  return 0;
}

/* Of the lookup and of the connection alone: only these two may open the unit's firewall, so error 10013 of anything else is no HTTPS_BLOCKED */
static int refused(Https *h, unsigned error)
{
  if (error == DENIED) h->answer.state = HTTPS_BLOCKED;
  return failed(h, error);
}

static int stopped(Https *h) { return __atomic_load_n(&h->stop, __ATOMIC_ACQUIRE); }

/* Whose the request is. Its thread keeps it when it gives the text to TLS, or ends before that; until then the caller can withdraw it. Whoever is first has it */
enum { UNDECIDED, KEPT, WITHDRAWN };

static int keeps(Https *h)
{
  int fate = UNDECIDED;
  return __atomic_compare_exchange_n(&h->fate, &fate, KEPT, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE) || fate == KEPT;
}

/* The ms until the next look at the clock and at stop. 0: it is over */
static int remaining(Https *h)
{
  int left = h->limit_ms ? (int)(h->began + h->limit_ms - GetTickCount()) : SLICE_MS;
  if (stopped(h)) return failed(h, CANCELLED);
  if (left <= 0) return failed(h, TIMED_OUT);
  return left < SLICE_MS ? left : SLICE_MS;
}

/* CE's lookup may block. The last of the two threads releases Winsock.
 * No further request can reuse it until the resolver has returned. */
static void release(Https *h)
{
  if (__atomic_sub_fetch(&h->owners, 1, __ATOMIC_ACQ_REL)) return;
  h->net.cleanup();
  FreeLibrary(h->library);
}

static DWORD lookup(void *request)
{
  static const BYTE port[4] = { 2, 0, 1, 187 };
  Https *h = request;
  Host *found = h->net.lookup(h->terms->host);
  if (!found) h->lookup_error = h->net.error();
  else if (found->family != 2 || found->length != 4 || !found->addresses || !found->addresses[0]) h->lookup_error = 11001;
  else {
    memcpy(h->address, port, 4);
    memcpy(h->address + 4, found->addresses[0], 4);
    h->lookup_error = 0;
  }
  release(h);
  __atomic_store_n(&h->resolving, 0, __ATOMIC_RELEASE);
  return 0;
}

static int resolve(Https *h)
{
  __atomic_store_n(&h->owners, 2, __ATOMIC_RELEASE);
  __atomic_store_n(&h->resolving, 1, __ATOMIC_RELEASE);
  HANDLE resolver = CreateThread(0, 0, lookup, h, 0, 0);
  if (!resolver) {
    unsigned error = GetLastError();
    __atomic_store_n(&h->resolving, 0, __ATOMIC_RELEASE);
    release(h);
    return failed(h, error);
  }
  DWORD result = WAIT_TIMEOUT;
  while (result == WAIT_TIMEOUT) {
    int left = remaining(h);
    if (!left) break;
    result = WaitForSingleObject(resolver, left);
    if (result != WAIT_OBJECT_0 && result != WAIT_TIMEOUT) failed(h, GetLastError());
  }
  CloseHandle(resolver);
  if (result != WAIT_OBJECT_0) return 0;
  if (!h->lookup_error) return 1;
  h->answer.state = HTTPS_NAME_NOT_FOUND;
  return refused(h, h->lookup_error);
}

enum Direction { CONNECTING, READING, WRITING };

/* A fragment buys more of quiet_ms, never of the other two limits. */
static int ready(Https *h, enum Direction way)
{
  DWORD quiet_ms = way == CONNECTING ? 0 : h->terms->quiet_ms, from = GetTickCount();
  for (;;) {
    int left = remaining(h);
    if (!left) return 0;
    if (quiet_ms && GetTickCount() - from >= quiet_ms) return failed(h, TIMED_OUT);
    Interval wait = { 0, left * 1000 };
    OneSocket io = { 1, h->fd }, except = io;
    int n = h->net.select(0, way == READING ? &io : 0, way != READING ? &io : 0, way == CONNECTING ? &except : 0, &wait);
    if (n < 0) return failed(h, h->net.error());
    if (!n) continue;
    if (way == CONNECTING && except.count) {
      int error = 0, bytes = sizeof error;
      if (h->net.option(h->fd, 0xffff, 0x1007, &error, &bytes)) return failed(h, h->net.error());
      return refused(h, error ? error : BAD_DATA);
    }
    return remaining(h) > 0;
  }
}

static int reach(Https *h)
{
  DWORD on = 1;
  if (h->net.ioctl(h->fd, 0x8004667e, &on)) return failed(h, h->net.error());
  if (!remaining(h)) return 0;
  if (!h->net.connect(h->fd, h->address, sizeof h->address)) return 1;
  int error = h->net.error();
  return error == WOULD_BLOCK ? ready(h, CONNECTING) : refused(h, error);
}

void https_wipe(void *data, unsigned n)
{
  volatile BYTE *p = data;
  while (n--) *p++ = 0;
}

static int set_time(br_x509_minimal_context *verifier)
{
  unsigned now = clock_seconds();
  if (now) br_x509_minimal_set_time(verifier, 719528 /* the days from year 0 to 1970 */ + now / 86400, now % 86400);
  return now != 0;
}

static int prepare(Https *h)
{
  static const uint16_t suites[] = {
    BR_TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256, BR_TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
  };
  static const br_hash_class *const hashes[] = { &br_sha256_vtable, &br_sha384_vtable, &br_sha512_vtable };
  br_x509_minimal_context *verifier = &h->verifier;
  br_ssl_engine_context *e = &h->client.eng;
  br_ssl_client_zero(&h->client);
  br_ssl_engine_set_versions(e, BR_TLS12, BR_TLS12);
  br_ssl_engine_set_all_flags(e, BR_OPT_NO_RENEGOTIATION);
  br_ssl_engine_set_suites(e, suites, sizeof suites / sizeof suites[0]);
  br_x509_minimal_init(verifier, &br_sha256_vtable, roots, sizeof roots / sizeof roots[0]);
  if (!set_time(verifier)) return failed(h, BR_ERR_X509_TIME_UNKNOWN);
  for (unsigned i = 0; i < sizeof hashes / sizeof hashes[0]; i++) {
    br_ssl_engine_set_hash(e, br_sha256_ID + i, hashes[i]);
    br_x509_minimal_set_hash(verifier, br_sha256_ID + i, hashes[i]);
  }
  br_ssl_engine_set_ec(e, &br_ec_all_m31);
  br_ssl_engine_set_ecdsa(e, br_ecdsa_i31_vrfy_asn1);
  br_ssl_engine_set_rsavrfy(e, br_rsa_i31_pkcs1_vrfy);
  br_x509_minimal_set_ecdsa(verifier, &br_ec_all_m31, br_ecdsa_i31_vrfy_asn1);
  br_x509_minimal_set_rsa(verifier, br_rsa_i31_pkcs1_vrfy);
  br_ssl_engine_set_x509(e, &verifier->vtable);
  br_ssl_engine_set_prf_sha256(e, br_tls12_sha256_prf);
  br_ssl_engine_set_aes_ctr(e, &br_aes_ct_ctr_vtable);
  br_ssl_engine_set_ghash(e, br_ghash_ctmul32);
  br_ssl_engine_set_gcm(e, &br_sslrec_in_gcm_vtable, &br_sslrec_out_gcm_vtable);
  br_ssl_engine_set_buffer(e, h->records, sizeof h->records, 1);

  BYTE seed[32];
  HANDLE core = LoadLibraryW(L"coredll.dll");
  BOOL (*random)(DWORD, BYTE *) = core ? GetProcAddressW(core, L"CeGenRandom") : 0;
  int ok = random && random(sizeof seed, seed);
  if (core) FreeLibrary(core);
  if (ok) br_ssl_engine_inject_entropy(e, seed, sizeof seed);
  https_wipe(seed, sizeof seed);
  if (!ok) return failed(h, BR_ERR_NO_RANDOM);
  return br_ssl_client_reset(&h->client, h->terms->host, 0) || failed(h, br_ssl_engine_last_error(e));
}

static void exchange(Https *h)
{
  br_ssl_engine_context *e = &h->client.eng;
  unsigned sent = 0, length = strlen(h->request.text);
  h->answer.state = HTTPS_TLS_REFUSED;
  while (remaining(h)) {
    unsigned state = br_ssl_engine_current_state(e);
    size_t n;
    if (state & BR_SSL_CLOSED) {
      unsigned error = br_ssl_engine_last_error(e);
      if (error) { h->answer.state = HTTPS_TLS_REFUSED; failed(h, error); }
      return;
    }
    if (state & BR_SSL_RECVAPP) {
      BYTE *p = br_ssl_engine_recvapp_buf(e, &n);
      HttpsWord word = sent == length ? h->terms->take(p, n) : HTTPS_REFUSE;
      if (word != HTTPS_GO_ON) {
        h->answer.state = word == HTTPS_ENOUGH ? HTTPS_DONE : HTTPS_REFUSED;
        return;
      }
      br_ssl_engine_recvapp_ack(e, n);
    } else if (state & BR_SSL_SENDREC) {
      BYTE *p = br_ssl_engine_sendrec_buf(e, &n);
      if (!ready(h, WRITING)) return;
      int done = h->net.send(h->fd, p, n, 0);
      if (done <= 0) {
        unsigned error = done ? h->net.error() : 10054;
        if (error == WOULD_BLOCK) continue;
        failed(h, error);
        return;
      }
      br_ssl_engine_sendrec_ack(e, done);
    } else if ((state & BR_SSL_SENDAPP) && sent < length) {
      if (!keeps(h)) { failed(h, CANCELLED); return; }
      BYTE *p = br_ssl_engine_sendapp_buf(e, &n);
      if (n > length - sent) n = length - sent;
      memcpy(p, h->request.text + sent, n);
      sent += n;
      br_ssl_engine_sendapp_ack(e, n);
      br_ssl_engine_flush(e, 0);
      if (sent == length) {
        https_wipe(&h->request, sizeof h->request);
        h->answer.state = HTTPS_BROKEN_OFF;
      }
    } else if (state & BR_SSL_RECVREC) {
      BYTE *p = br_ssl_engine_recvrec_buf(e, &n);
      if (!ready(h, READING)) return;
      int done = h->net.recv(h->fd, p, n, 0);
      if (done <= 0) {
        unsigned error = done ? h->net.error() : 10054;
        if (error == WOULD_BLOCK) continue;
        failed(h, error);
        return;
      }
      br_ssl_engine_recvrec_ack(e, done);
    } else {
      failed(h, BAD_DATA);
      return;
    }
  }
}

static void run(Https *h)
{
  DWORD info[128];
  h->answer.state = HTTPS_TLS_REFUSED;
  if (!prepare(h)) return;
  h->answer.state = HTTPS_NO_NETWORK;
  h->library = LoadLibraryW(L"ws2.dll");
  if (!h->library || !load(&h->net, h->library)) {
    failed(h, GetLastError());
    if (h->library) FreeLibrary(h->library);
    return;
  }
  int error = h->net.startup(0x0202, info);
  if (error) {
    failed(h, error);
    FreeLibrary(h->library);
    return;
  }
  h->answer.state = HTTPS_NOT_REACHED;
  h->limit_ms = h->terms->connect_ms;
  if (resolve(h) && remaining(h)) {
    h->fd = h->net.socket(2, 1, 6);
    if (h->fd == (unsigned)-1) failed(h, h->net.error());
    else {
      if (reach(h) && remaining(h)) {
        h->limit_ms = h->terms->whole_ms;
        exchange(h);
      }
      if (h->net.close(h->fd) && !h->answer.error) h->answer.error = h->net.error();
    }
  }
  release(h);
}

static DWORD fetch(void *request)
{
  Https *h = request;
  h->began = GetTickCount();
  if (!stopped(h)) run(h);
  keeps(h);
  https_wipe(&h->request, sizeof h->request);
  https_wipe(h->records, sizeof h->records);
  https_wipe(&h->client, sizeof h->client);
  https_wipe(&h->verifier, sizeof h->verifier);
  h->answer.ms = GetTickCount() - h->began;
  return 0;
}

int https_idle(Https *h) { return !h->worker && !h->pending && !__atomic_load_n(&h->resolving, __ATOMIC_ACQUIRE); }

int https_ask(Https *h, const HttpsTerms *terms, const HttpsRequest *request)
{
  if (!https_idle(h)) return 0;
  h->terms = terms;
  h->request = *request;
  h->answer = (HttpsAnswer){ .state = HTTPS_NO_NETWORK };
  h->pending = 1;
  __atomic_store_n(&h->stop, 0, __ATOMIC_RELEASE);
  __atomic_store_n(&h->fate, UNDECIDED, __ATOMIC_RELEASE);
  h->worker = CreateThread(0, 0, fetch, h, 0, 0);
  if (!h->worker) {
    h->answer.error = GetLastError();
    https_wipe(&h->request, sizeof h->request);
  }
  return 1;
}

static int finished(Https *h, DWORD ms)
{
  if (!h->worker) return 1;
  if (WaitForSingleObject(h->worker, ms) != WAIT_OBJECT_0) return 0;
  if (!CloseHandle(h->worker) && !h->answer.error) h->answer.error = GetLastError();
  h->worker = 0;
  return 1;
}

int https_answer(Https *h, HttpsAnswer *to)
{
  if (!h->pending || !finished(h, 0)) return 0;
  *to = h->answer;
  h->pending = 0;
  return 1;
}

int https_withdraw(Https *h)
{
  int fate = UNDECIDED;
  if (!h->worker || !__atomic_compare_exchange_n(&h->fate, &fate, WITHDRAWN, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) return 0;
  __atomic_store_n(&h->stop, 1, __ATOMIC_RELEASE);
  return 1;
}

int https_end(Https *h)
{
  __atomic_store_n(&h->stop, 1, __ATOMIC_RELEASE);
  if (!finished(h, 480)) return 0;
  h->pending = 0;
  return 1;
}
