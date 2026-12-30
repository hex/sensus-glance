/* SPDX-License-Identifier: MIT */
#include "fetch.h"
#include "packs.h"

#define HOST "raw.githubusercontent.com"

enum { HEAD_MOST = 8192, HEAD_END = 4 }; /* bytes of a head, and of its end, two line breaks */

static Https https;
/* Written by take on the request's thread, but for begun only until that is over */
static struct {
  int begun; /* atomic */
  char start[12]; /* "HTTP/1.1 200" */
  unsigned bytes, ends; /* of the head; how many bytes of its end the last ones are */
  int status;
  int not_written;
  unsigned disk_error;
} answer;

static int status_of(const char start[12])
{
  if (memcmp(start, "HTTP/1.", 7) || start[8] != ' ') return 0;
  int status = 0;
  for (int i = 9; i < 12; i++) {
    if (start[i] < '0' || start[i] > '9') return 0;
    status = status * 10 + start[i] - '0';
  }
  return status;
}

/* The length is that of the list: what the server says of it is not looked at. */
static HttpsWord take(const BYTE *p, unsigned n)
{
  __atomic_store_n(&answer.begun, 1, __ATOMIC_RELEASE);
  for (; n && answer.ends < HEAD_END; p++, n--) {
    if (answer.bytes == HEAD_MOST) return HTTPS_REFUSE;
    if (answer.bytes < sizeof answer.start) answer.start[answer.bytes] = *p;
    if (++answer.bytes == sizeof answer.start) answer.status = status_of(answer.start);
    answer.ends = *p == "\r\n\r\n"[answer.ends] ? answer.ends + 1 : *p == '\r';
  }
  if (answer.status != 200 && (answer.bytes >= sizeof answer.start || answer.ends == HEAD_END)) return HTTPS_REFUSE;
  if (!n) return HTTPS_GO_ON;
  switch (pack_add(p, n)) {
    case PACK_GOES_ON: return HTTPS_GO_ON;
    case PACK_THERE: return HTTPS_ENOUGH;
    case PACK_WRONG: break;
    case PACK_NOT_WRITTEN: answer.disk_error = GetLastError(); answer.not_written = 1; break;
  }
  return HTTPS_REFUSE;
}

/* The third stops a server that sends a byte now and then: the weather waits for the pack in hand. */
static const HttpsTerms terms = { .host = HOST, .connect_ms = 10000, .whole_ms = 15 * 60000, .quiet_ms = 30000, .take = take };

int fetch_ask(int pack)
{
  static const char prefix[] = "GET /hex/sensus-glance-pictures/main/";
  static const char suffix[] = ".pack HTTP/1.1\r\nHost: " HOST "\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n";
  HttpsRequest request;
  char *p = request.text + sizeof prefix - 1;
  _Static_assert(sizeof prefix + PACK_NAME + sizeof suffix <= sizeof request.text, "GET fits");
  memcpy(request.text, prefix, sizeof prefix - 1);
  for (const wchar_t *name = pack_entry(pack)->name; *name; name++) *p++ = (char)*name;
  memcpy(p, suffix, sizeof suffix);
  memset(&answer, 0, sizeof answer);
  return https_ask(&https, &terms, &request);
}

int fetch_begun(void) { return __atomic_load_n(&answer.begun, __ATOMIC_ACQUIRE); }

/* A server that has closed the connection in good order after its head has sent all that it wanted to: too little, or take would have had enough. */
static FetchEnd end_of(const HttpsAnswer *over)
{
  if (over->state == HTTPS_DONE) return FETCH_THERE;
  if (answer.not_written) return FETCH_NOT_WRITTEN;
  if (over->state == HTTPS_REFUSED && answer.begun) return FETCH_REFUSED;
  if (over->state == HTTPS_BROKEN_OFF && !over->error && answer.ends == HEAD_END) return FETCH_REFUSED;
  return FETCH_FAILED;
}

int fetch_answer(FetchAnswer *to)
{
  HttpsAnswer over;
  if (!https_answer(&https, &over)) return 0;
  pack_drop();
  *to = (FetchAnswer){ end_of(&over), over.state, answer.not_written ? answer.disk_error : over.error, answer.status };
  return 1;
}

int fetch_end(void)
{
  if (!https_end(&https)) return 0;
  pack_drop();
  return 1;
}
