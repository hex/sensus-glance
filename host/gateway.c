/* SPDX-License-Identifier: MIT */
#include "gateway.h"
#include "log.h"

enum { DENIED = 10013, WOULD_BLOCK = 10035, TIMED_OUT = 10060, BAD_DATA = 13, CANCELLED = 995 };
enum { CONNECT_MS = 5000, REPLY_MS = 3000, PENDING_MS = 5000, SLICE_MS = 40 };
typedef struct { unsigned count, fd; } OneSocket;
typedef struct { long seconds, micros; } Interval;
_Static_assert(sizeof(OneSocket) == 8 && sizeof(Interval) == 8, "CE Winsock ABI");

typedef struct {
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
static GatewayAnswer answer;
static Winsock net;
static unsigned fd;
static DWORD deadline;

static int load(HANDLE dll)
{
#define NEED(field, name) if (!(net.field = GetProcAddressW(dll, L##name))) return 0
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

static int failed(unsigned error)
{
  answer.error = error;
  if (error == DENIED && answer.state == GW_NOT_REACHED) answer.state = GW_BLOCKED;
  return 0;
}

static int stopped(void) { return __atomic_load_n(&stop, __ATOMIC_ACQUIRE); }

enum Direction { CONNECTING, READING, WRITING };

/* Neither fragments nor alive checks buy another timeout. */
static int ready(enum Direction way)
{
  while (!stopped()) {
    int left = (int)(deadline - GetTickCount());
    if (left <= 0) return failed(TIMED_OUT);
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
    if ((int)(deadline - GetTickCount()) <= 0) return failed(TIMED_OUT);
    if (!stopped()) return 1;
  }
  return failed(CANCELLED);
}

static int reach(void)
{
  /* sockaddr_in: family in host order, port and address in network order. */
  static const BYTE address[16] __attribute__((aligned(4))) = { 2, 0, 0x34, 0x58, 198, 18, 32, 1 };
  DWORD on = 1;
  if (net.ioctl(fd, 0x8004667e, &on)) return failed(net.error());
  if (stopped()) return failed(CANCELLED);
  deadline = GetTickCount() + CONNECT_MS;
  if (!net.connect(fd, address, sizeof address)) return 1;
  int error = net.error();
  return error == WOULD_BLOCK ? ready(CONNECTING) : failed(error);
}

static int write_all(const BYTE *data, int bytes)
{
  while (bytes) {
    if (!ready(WRITING)) return 0;
    int n = net.send(fd, data, bytes, 0);
    if (n < 0) {
      int error = net.error();
      if (error == WOULD_BLOCK) continue;
      return failed(error);
    }
    if (!n) return failed(10054);
    data += n;
    bytes -= n;
  }
  return 1;
}

static int read_all(BYTE *data, int bytes)
{
  while (bytes) {
    if (!ready(READING)) return 0;
    int n = net.recv(fd, data, bytes, 0);
    if (n < 0) {
      int error = net.error();
      if (error == WOULD_BLOCK) continue;
      return failed(error);
    }
    if (!n) return 0;
    data += n;
    bytes -= n;
  }
  return 1;
}

static unsigned word(const BYTE *p) { return p[0] * 256u + p[1]; }

static void exchange(void)
{
  static const BYTE activate[] = { 2, 0xfd, 0, 5, 0, 0, 0, 7, 0x0e, 0x80, 0, 0, 0, 0, 0 };
  static const BYTE pressure[] = { 2, 0xfd, 0x80, 1, 0, 0, 0, 7, 0x0e, 0x80, 0x16, 0x30, 0x22, 0xf4, 0x0b };
  static const BYTE alive[] = { 2, 0xfd, 0, 8, 0, 0, 0, 2, 0x0e, 0x80 };
  BYTE header[8], data[256];
  int waits = 0;
  answer.state = GW_CLOSED;
  deadline = GetTickCount() + REPLY_MS;
  if (!write_all(activate, sizeof activate)) return;
  for (;;) {
    if (!read_all(header, sizeof header)) return;
    unsigned type = word(header + 2), n = word(header + 6);
    if (word(header) != 0x02fd || word(header + 4) || n > sizeof data) break;
    if (!read_all(data, n)) return;
    if (type == 7) {
      if (n) break;
      if (!write_all(alive, sizeof alive)) return;
      continue;
    }
    if (type == 0 && n == 1) {
      answer.code = data[0];
      if (answer.state == GW_CLOSED) answer.state = GW_NOT_ADMITTED;
      return;
    }
    if (answer.state == GW_CLOSED) {
      if (type != 6 || n < 5 || word(data) != 0x0e80) break;
      answer.code = data[4];
      if (answer.code != 0x10) { answer.state = GW_NOT_ADMITTED; return; }
      answer.state = GW_NO_REPLY;
      deadline = GetTickCount() + REPLY_MS;
      if (!write_all(pressure, sizeof pressure)) return;
      continue;
    }
    if (n < 5 || word(data + 2) != 0x0e80) break;
    if (type == 0x8003) { answer.code = data[4]; return; }
    if (type == 0x8002) continue;
    if (type != 0x8001 || word(data) != 0x1630) break;
    if (n == 8 && data[4] == 0x62 && word(data + 5) == 0xf40b) {
      answer.code = 0x62;
      answer.kpa = data[7];
      answer.state = GW_ANSWERED;
      return;
    }
    if (n != 7 || word(data + 4) != 0x7f22) break;
    answer.code = data[6];
    if (answer.code != 0x78) { answer.state = GW_REFUSED; return; }
    if (++waits > 3) { failed(TIMED_OUT); return; }
    deadline = GetTickCount() + PENDING_MS;
  }
  failed(BAD_DATA);
}

static void cleanup_error(const wchar_t *what, unsigned error)
{
  if (!answer.error) answer.error = error;
  ihu_log(L"[gateway] %s failed: %u", what, error);
}

static DWORD check(void *unused)
{
  DWORD start = GetTickCount(), info[128];               /* room for WSADATA on 32-bit CE */
  (void)unused;
  HANDLE dll = LoadLibraryW(L"ws2.dll");
  if (!dll || !load(dll)) {
    answer.error = GetLastError();
  } else if (!stopped()) {
    answer.error = net.startup(0x0202, info);
    if (!answer.error) {
      answer.state = GW_NOT_REACHED;
      fd = net.socket(2, 1, 6);
      if (fd == (unsigned)-1) failed(net.error());
      else {
        if (reach()) exchange();
        if (net.close(fd)) cleanup_error(L"closesocket", net.error());
      }
      if (net.cleanup()) cleanup_error(L"WSACleanup", net.error());
    }
  }
  if (dll && !FreeLibrary(dll)) cleanup_error(L"FreeLibrary", GetLastError());
  answer.ms = GetTickCount() - start;
  return 0;
}

/* Only Qt owns the handle. The worker owns the answer until its handle is signalled. */
int gateway_ask(void)
{
  if (worker || pending) return 0;
  answer = (GatewayAnswer){ GW_NO_NETWORK, 0, -1, -1, 0, 0 };
  pending = 1;
  if (!unit_car_calls()) { answer.state = GW_BLOCKED; answer.error = 5; return 1; }
  __atomic_store_n(&stop, 0, __ATOMIC_RELEASE);
  worker = CreateThread(0, 0, check, 0, 0, 0);
  if (!worker) { answer.state = GW_NOT_REACHED; answer.error = GetLastError(); }
  return 1;
}

static int finished(DWORD ms)
{
  if (!worker) return 1;
  DWORD result = WaitForSingleObject(worker, ms);
  if (result != WAIT_OBJECT_0) {
    if (result != WAIT_TIMEOUT || ms)
      ihu_log(L"[gateway] waiting for worker: %u", result == WAIT_TIMEOUT ? result : GetLastError());
    return 0;
  }
  if (!CloseHandle(worker)) cleanup_error(L"CloseHandle", GetLastError());
  worker = 0;
  return 1;
}

int gateway_answer(GatewayAnswer *to)
{
  if (!pending || !finished(0)) return 0;
  *to = answer;
  pending = 0;
  return 1;
}

int gateway_end(void)
{
  __atomic_store_n(&stop, 1, __ATOMIC_RELEASE);
  if (!finished(480)) return 0;
  pending = 0;
  return 1;
}
