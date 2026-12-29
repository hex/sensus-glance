/* SPDX-License-Identifier: MIT */
/* Failure cases, before implementation:
 * - Reject impossible coordinates, second request, unread result, thread creation failure.
 * - Missing DLL, export, entropy or UTC. Startup, resolver, socket, ioctl, connect,
 *   select, SO_ERROR, read, write and cleanup may fail. Denial ends the attempt.
 * - DNS can outlive cancellation. Bound waits, partial I/O, stalls and tick wrap.
 * - Reset, wrong name, expired, unknown signer, damaged record or no common suite.
 * - Non-200, redirect, malformed status/header, conflicting framing, huge length,
 *   split chunk lines/data, missing terminator, early EOF, oversized wire response.
 * - Truncated JSON, garbage, embedded NUL, invalid escapes, deep nesting, unrelated
 *   names, duplicates, missing fields, wrong types/counts, overflow, unknown code.
 * - Never publish a partial result or retain the request after a failure.
 */
#include "weather_answer.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static const unsigned char real[] =
  "{\"latitude\":52.506966,\"longitude\":13.39165,\"generationtime_ms\":0.052094459533691406,\"utc_offset_seconds\":0,\"timezone\":\"GMT\",\"timezone_abbreviation\":\"GMT\",\"elevation\":43.0,\"current_units\":{\"time\":\"unixtime\",\"interval\":\"seconds\",\"temperature_2m\":\"°C\",\"weather_code\":\"wmo code\",\"cloud_cover\":\"%\",\"is_day\":\"\"},\"current\":{\"time\":1798530300,\"interval\":900,\"temperature_2m\":6.6,\"weather_code\":3,\"cloud_cover\":100,\"is_day\":1},\"daily_units\":{\"time\":\"unixtime\",\"sunrise\":\"unixtime\",\"sunset\":\"unixtime\"},\"daily\":{\"time\":[1798502400,1798588800],\"sunrise\":[1798528632,1798615033],\"sunset\":[1798556380,1798642836]}}";

#define CURRENT "{\"time\":7,\"temperature_2m\":-0.5,\"weather_code\":85,\"cloud_cover\":0}"
#define DAYS "\"daily\":{\"sunset\":[3,4],\"sunrise\":[1,2]}"
#define BODY "{" DAYS ",\"current\":" CURRENT "}"
#define HTTP "HTTP/1.1 200 OK\r\n"
#define CHUNK HTTP "Transfer-Encoding: Chunked\r\n\r\n"

static void reject(const char *s)
{
  Weather w = { .temperature = 77 };
  assert(!weather_parse((const unsigned char *)s, (unsigned)strlen(s), &w));
  assert(w.temperature == 77);
}

static void reply(const char *s, WeatherState state, int status)
{
  unsigned char data[9200];
  unsigned n = (unsigned)strlen(s);
  WeatherAnswer a = { 0 };
  memcpy(data, s, n);
  if (state == WEATHER_ANSWERED)
    for (unsigned i = 0; i < n; i++) assert(!weather_http(data, i, &a));
  assert(weather_http(data, n, &a));
  assert(a.state == state && a.status == status);
  if (state == WEATHER_ANSWERED) assert(a.weather.temperature == -1 && a.weather.sky == SKY_SNOW);
}

int main(void)
{
  Weather w;
  for (unsigned i = 0; i < sizeof real - 1; i++) assert(!weather_parse(real, i, &w));
  assert(!weather_parse(real, sizeof real, &w));
  assert(weather_parse(real, sizeof real - 1, &w));
  assert(w.time == 1798530300 && w.temperature == 7 && w.cloud_cover == 100 && w.sky == SKY_CLEAR);
  assert(w.sunrise[0] == 1798528632 && w.sunrise[1] == 1798615033);
  assert(w.sunset[0] == 1798556380 && w.sunset[1] == 1798642836);
  reject(BODY "0");
  reject("{\"current\":" CURRENT "}");
  reject("{" DAYS "," DAYS ",\"current\":" CURRENT "}");
  reject("{" DAYS ",\"current\":" CURRENT ",\"curr\\u0065nt\":null}");
  reject("{" DAYS ",\"extra\":{\"current\":" CURRENT "}}");
  reject("{\"daily\":{\"sunset\":[1,2,3],\"sunrise\":[1,null]},\"current\":" CURRENT "}");
  reject("{" DAYS ",\"current\":" CURRENT ",\"x\":[[[[[[[[[[[[[[[[[0]]]]]]]]]]]]]]]]]}");
  reject("{" DAYS ",\"current\":{\"time\":4294967296,\"temperature_2m\":1,\"weather_code\":0,\"cloud_cover\":0}}");
  reject("{" DAYS ",\"current\":{\"time\":0,\"temperature_2m\":1,\"weather_code\":0,\"cloud_cover\":101}}");
  reject("{" DAYS ",\"current\":{\"time\":0,\"temperature_2m\":1,\"weather_code\":null,\"cloud_cover\":0}}");
  reject("{\"daily\":{\"sunset\":[1,2],\"sunrise\":[1,null]},\"current\":" CURRENT "}");
  reject("{\"daily\":{\"sunset\":[1],\"sunrise\":[1,2]},\"current\":" CURRENT "}");
  char buf[9500];
  const char *bad[] = { "null", "\"4\"", "00", "1.", "1e", "2147483647.5", "-99999999999999999999",
                        "1,\"temperature_2m\":0", "1,\"time\":7", "1,\"x\":\"\\q\"", "99.5", "-99.5", "100", "-100" };
  for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) {
    snprintf(buf, sizeof buf, "{" DAYS ",\"current\":{\"time\":7,\"temperature_2m\":%s,\"weather_code\":3,\"cloud_cover\":1}}", bad[i]);
    reject(buf);
  }
  const char *edge[] = { "99.4", "-99.4" };
  for (int i = 0; i < 2; i++) {
    int n = snprintf(buf, sizeof buf, "{" DAYS ",\"current\":{\"time\":7,\"temperature_2m\":%s,\"weather_code\":3,\"cloud_cover\":1}}", edge[i]);
    assert(weather_parse((unsigned char *)buf, n, &w) && w.temperature == (i ? -99 : 99));
  }
  const int clear[] = {0,1,2,3,45,48,-1};
  const int rain[] = {51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,80,81,82,95,96,97,99,-1};
  const int snow[] = {71,72,73,74,75,76,77,85,86,-1};
  const int *codes[] = {clear, rain, snow};
  for (int code = -1; code <= 101; code++) {
    int expected = -1;
    for (int s = 0; s < 3; s++)
      for (const int *c = codes[s]; *c >= 0; c++) if (*c == code) expected = s;
    int n = snprintf(buf, sizeof buf, "{" DAYS ",\"other\":[true,null,{\"time\":2e3}],\"current\":{\"cloud_cover\":42,"
                    "\"weather_code\":%d,\"temperature_2m\":-1.499,\"time\":4294967295}}", code);
    if (expected < 0) reject(buf);
    else {
      assert(weather_parse((unsigned char *)buf, n, &w));
      assert((int)w.sky == expected && w.temperature == -1 && w.time == 4294967295u);
    }
  }
  snprintf(buf, sizeof buf, HTTP "content-Length: %u\r\n\r\n" BODY, (unsigned)sizeof BODY - 1);
  reply(buf, WEATHER_ANSWERED, 200);
  int pos = snprintf(buf, sizeof buf, CHUNK);
  for (const char *p = BODY; *p; p++) pos += snprintf(buf + pos, sizeof buf - pos, "1\r\n%c\r\n", *p);
  strcpy(buf + pos, "0\r\n\r\n");
  reply(buf, WEATHER_ANSWERED, 200);
  reply(HTTP "Content-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n", WEATHER_NOT_UNDERSTOOD, 200);
  reply(HTTP "Content-Length: 9999999999999999999\r\n\r\n", WEATHER_NOT_UNDERSTOOD, 200);
  reply(CHUNK "FFFFFFFFFFFFFFFF\r\n", WEATHER_NOT_UNDERSTOOD, 200);
  reply(CHUNK "1\r\naxy", WEATHER_NOT_UNDERSTOOD, 200);
  reply("HTTP/1.1 302 Found\r\n", WEATHER_HTTP_ERROR, 302);
  reply("HTTP/1.1 429 Busy\r\n", WEATHER_HTTP_ERROR, 429);
  reply("HTTP/1.1 500 Error\r\n", WEATHER_HTTP_ERROR, 500);
  WeatherAnswer a = { 0 };
  unsigned char short_body[] = HTTP "Content-Length: 4\r\n\r\n{}";
  assert(!weather_http(short_body, sizeof short_body - 1, &a) && a.state == WEATHER_NOT_UNDERSTOOD);
  assert(weather_http((unsigned char *)buf, 9216, &a) && a.state == WEATHER_NOT_UNDERSTOOD);
  puts("PASS weather JSON and HTTP");
}
