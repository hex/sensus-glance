/* SPDX-License-Identifier: MIT */
#include "weather_answer.h"

typedef unsigned char Byte;
typedef struct { const Byte *p, *end; } Input;

static int peek(Input *in) { return in->p < in->end ? *in->p : -1; }

static int take(Input *in, int c)
{
  if (peek(in) != c) return 0;
  in->p++;
  return 1;
}

static int space(Input *in)
{
  while (take(in, ' ') || take(in, '\t') || take(in, '\r') || take(in, '\n')) {}
  return peek(in);
}

static int digit(int c) { return c >= '0' && c <= '9'; }
static int lower(int c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }

static int hex(int c)
{
  if (digit(c)) return c - '0';
  c = lower(c);
  return c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
}

static int literal(Input *in, const char *s)
{
  while (*s) if (!take(in, *s++)) return 0;
  return 1;
}

/* Known names are short ASCII. Decode escapes too, so a duplicate cannot hide. */
static int string(Input *in, char *key)
{
  int n = 0;
  if (!take(in, '"')) return 0;
  while (!take(in, '"')) {
    int c = peek(in);
    if (c < 32) return 0;
    in->p++;
    if (c == '\\') {
      if (take(in, 'u')) {
        c = 0;
        for (int i = 0; i < 4; i++) {
          int d = hex(peek(in));
          if (d < 0) return 0;
          c = c * 16 + d;
          in->p++;
        }
      } else {
        const char *esc = "\"\\/bfnrt";
        while (*esc && !take(in, *esc)) esc++;
        if (!*esc) return 0;
        c = '?';
      }
    } else if (c >= 128) {
      if (c < 194 || c > 244) return 0;
      int next = peek(in);
      if ((c == 224 && next < 160) || (c == 237 && next >= 160) ||
          (c == 240 && next < 144) || (c == 244 && next >= 144)) return 0;
      for (int i = c < 224 ? 1 : c < 240 ? 2 : 3; i; i--) {
        if (peek(in) < 128 || peek(in) > 191) return 0;
        in->p++;
      }
    }
    if (key && n < 16) key[n++] = c > 0 && c < 128 ? (char)c : '?';
  }
  if (key) key[n] = 0;
  return 1;
}

static int natural(Input *in, unsigned *out)
{
  unsigned n = 0;
  if (!digit(peek(in))) return 0;
  if (!take(in, '0')) {
    while (digit(peek(in))) {
      unsigned d = *in->p++ - '0';
      if (out && n > (0xffffffffu - d) / 10) return 0;
      n = n * 10 + d;
    }
  }
  if (out) *out = n;
  return 1;
}

/* Open-Meteo sends decimal degrees. Only the first fractional digit rounds. */
static int decimal(Input *in, int *out)
{
  int negative = take(in, '-');
  unsigned n = 0;
  if (!natural(in, out ? &n : 0) || n > 2147483647) return 0;
  if (take(in, '.')) {
    if (!digit(peek(in))) return 0;
    if (peek(in) >= '5') n++;
    while (digit(peek(in))) in->p++;
  }
  if (out) {
    if (n > 2147483647) return 0;
    *out = negative ? -(int)n : (int)n;
  } else if (take(in, 'e') || take(in, 'E')) {
    if (!take(in, '-')) take(in, '+');
    if (!digit(peek(in))) return 0;
    while (digit(peek(in))) in->p++;
  }
  return 1;
}

static int sky(unsigned code, Sky *to)
{
  if (code <= 3 || code == 45 || code == 48) *to = SKY_CLEAR;
  else if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82) ||
           (code >= 95 && code <= 97) || code == 99) *to = SKY_RAIN;
  else if ((code >= 71 && code <= 77) || code == 85 || code == 86) *to = SKY_SNOW;
  else return 0;
  return 1;
}

static int pair(Input *in, unsigned *times)
{
  if (!take(in, '[')) return 0;
  space(in);
  if (!natural(in, times) || space(in) != ',') return 0;
  in->p++;
  space(in);
  if (!natural(in, times + 1)) return 0;
  space(in);
  return take(in, ']');
}

enum Field { OTHER, ROOT, CURRENT, DAILY, TIME, TEMP, CODE, COVER, RISE, SET };

static enum Field field(enum Field parent, const char *key)
{
  static const char *names[] = { "", "", "current", "daily", "time", "temperature_2m",
                                 "weather_code", "cloud_cover", "sunrise", "sunset" };
  int first = parent == ROOT ? CURRENT : parent == CURRENT ? TIME : RISE;
  int last = parent == ROOT ? DAILY : parent == CURRENT ? COVER : SET;
  for (int i = first; i <= last; i++) {
    const char *s = names[i], *p = key;
    while (*s && *s == *p) { s++; p++; }
    if (!*s && !*p) return (enum Field)i;
  }
  return OTHER;
}

static int value(Input *in, int depth, enum Field f, Weather *w)
{
  if (depth > 16) return 0;
  int c = space(in);
  unsigned n;
  switch (f) {
    case TIME: return natural(in, &w->time);
    case TEMP: return decimal(in, &w->temperature) && w->temperature >= -99 && w->temperature <= 99;
    case CODE: return natural(in, &n) && sky(n, &w->sky);
    case COVER:
      if (!natural(in, &n) || n > 100) return 0;
      w->cloud_cover = (int)n;
      return 1;
    case RISE: return pair(in, w->sunrise);
    case SET: return pair(in, w->sunset);
    case OTHER:
      if (c == '"') return string(in, 0);
      if (c == 'n') return literal(in, "null");
      if (c == 't') return literal(in, "true");
      if (c == 'f') return literal(in, "false");
      if (c != '[' && c != '{') return decimal(in, 0);
      break;
    default: if (c != '{') return 0;
  }
  in->p++;
  int end = c == '[' ? ']' : '}';
  unsigned seen = 0;
  if (space(in) == end) { in->p++; return f == OTHER; }
  do {
    enum Field child = OTHER;
    if (c == '{') {
      char key[17];
      space(in);
      if (!string(in, key) || space(in) != ':') return 0;
      in->p++;
      if (f != OTHER) child = field(f, key);
      if (child != OTHER) {
        if (seen & (1u << child)) return 0;
        seen |= 1u << child;
      }
    }
    if (!value(in, depth + 1, child, w)) return 0;
    space(in);
  } while (take(in, ','));
  if (!take(in, end)) return 0;
  if (f == ROOT) return seen == ((1 << CURRENT) | (1 << DAILY));
  if (f == CURRENT) return seen == ((1 << TIME) | (1 << TEMP) | (1 << CODE) | (1 << COVER));
  if (f == DAILY) return seen == ((1 << RISE) | (1 << SET));
  return 1;
}

int weather_parse(const Byte *body, unsigned length, Weather *to)
{
  if (!body || !length || length > WEATHER_LIMIT) return 0;
  Input in = { body, body + length };
  Weather w = { 0 };
  if (!value(&in, 0, ROOT, &w) || space(&in) != -1) return 0;
  *to = w;
  return 1;
}

static int line(Input *in, Input *out)
{
  out->p = in->p;
  while (in->p < in->end && peek(in) != '\r') {
    if (peek(in) < 32 && peek(in) != '\t') return -1;
    in->p++;
  }
  out->end = in->p;
  if (!take(in, '\r') || in->p == in->end) return 0;
  return take(in, '\n') ? 1 : -1;
}

static int matches(Input in, const char *s)
{
  while (*s) {
    if (lower(peek(&in)) != *s++) return 0;
    in.p++;
  }
  return in.p == in.end;
}

static int size_of(Input *in, int base)
{
  int n = 0, d;
  const Byte *start = in->p;
  while ((d = hex(peek(in))) >= 0 && d < base) {
    n = base * n + d;
    if (n > WEATHER_LIMIT) return -1;
    in->p++;
  }
  return start == in->p ? -1 : n;
}

/* Leave fragments untouched until the last chunk and trailer have arrived. */
static int chunks(Input in, Byte *out)
{
  int total = 0;
  Input part;
  for (;;) {
    int ok = line(&in, &part);
    if (ok != 1) return ok;
    int n = size_of(&part, 16);
    if (n < 0 || (part.p != part.end && !take(&part, ';'))) return -1;
    if (!n) {
      do {
        ok = line(&in, &part);
        if (ok != 1) return ok;
      } while (part.p != part.end);
      return total && in.p == in.end ? total : -1;
    }
    if (in.end - in.p < n + 2) return 0;
    if (out) for (int i = 0; i < n; i++) out[total + i] = in.p[i];
    total += n;
    in.p += n;
    if (!literal(&in, "\r\n")) return -1;
  }
}

int weather_http(Byte *data, unsigned length, WeatherAnswer *to)
{
  to->state = WEATHER_NOT_UNDERSTOOD;
  if (length > WEATHER_LIMIT) return 1;
  Input in = { data, data + length }, h;
  int ok = line(&in, &h);
  if (ok != 1) return ok < 0;
  if (!literal(&h, "HTTP/1.") || !(take(&h, '1') || take(&h, '0')) || !take(&h, ' ') ||
      h.end - h.p < 3 || !digit(h.p[0]) || !digit(h.p[1]) || !digit(h.p[2]) ||
      (h.end - h.p > 3 && h.p[3] != ' ')) return 1;
  int status = (h.p[0] - '0') * 100 + (h.p[1] - '0') * 10 + h.p[2] - '0';
  if (status < 100 || status > 599) return 1;
  to->status = status;
  if (status != 200) { to->state = WEATHER_HTTP_ERROR; return 1; }

  int count = -1, chunked = 0;
  for (;;) {
    ok = line(&in, &h);
    if (ok != 1) return ok < 0;
    if (h.p == h.end) break;
    Input name = h;
    while (h.p != h.end && peek(&h) != ':') {
      if (peek(&h) <= 32) return 1;
      h.p++;
    }
    name.end = h.p;
    if (name.p == name.end || !take(&h, ':')) return 1;
    space(&h);
    while (h.end > h.p && (h.end[-1] == ' ' || h.end[-1] == '\t')) h.end--;
    if (matches(name, "content-length")) {
      if (chunked || count >= 0) return 1;
      count = size_of(&h, 10);
      if (count < 0 || h.p != h.end) return 1;
    } else if (matches(name, "transfer-encoding")) {
      if (chunked || count >= 0 || !matches(h, "chunked")) return 1;
      chunked = 1;
    }
  }
  Byte *body = data + (in.p - data);
  if (chunked) {
    count = chunks(in, 0);
    if (count <= 0) return count < 0;
    chunks(in, body);
  } else {
    if (count < 0 || count > WEATHER_LIMIT - (body - data) || in.end - in.p > count) return 1;
    if (in.end - in.p < count) return 0;
  }
  if (weather_parse(body, count, &to->weather)) to->state = WEATHER_ANSWERED;
  return 1;
}
