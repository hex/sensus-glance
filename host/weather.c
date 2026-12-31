/* SPDX-License-Identifier: MIT */
#include "weather_answer.h"
#include "https.h"

#define HOST "api.open-meteo.com"

static Https https;
static WeatherAnswer answer = { .state = WEATHER_NOT_UNDERSTOOD };
static BYTE response[WEATHER_LIMIT];
static unsigned bytes;

static HttpsWord take(const BYTE *p, unsigned n)
{
  if (n > WEATHER_LIMIT - bytes) {
    /* Keep the status even if the first TLS record is already too big. */
    if (!bytes) {
      WeatherAnswer header = { 0 };
      memcpy(response, p, WEATHER_LIMIT);
      weather_http(response, WEATHER_LIMIT, &header);
      answer.status = header.status;
    }
    return HTTPS_REFUSE;
  }
  memcpy(response + bytes, p, n);
  bytes += n;
  if (weather_http(response, bytes, &answer)) return HTTPS_ENOUGH;
  return bytes == WEATHER_LIMIT ? HTTPS_REFUSE : HTTPS_GO_ON;
}

static const HttpsTerms terms = { .host = HOST, .connect_ms = 10000, .whole_ms = 15000, .take = take };

/* Only between two requests: take writes all three on the request's thread. */
static void forget(void)
{
  https_wipe(response, sizeof response);
  bytes = 0;
  answer = (WeatherAnswer){ .state = WEATHER_NOT_UNDERSTOOD };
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
  HttpsRequest request;
  _Static_assert(sizeof prefix + sizeof middle + sizeof suffix + 12 <= sizeof request.text, "GET fits");
  if (latitude_tenths < -900 || latitude_tenths > 900 || longitude_tenths < -1800 || longitude_tenths > 1800) return 0;
  memcpy(request.text, prefix, sizeof prefix - 1);
  char *p = coordinate(request.text + sizeof prefix - 1, latitude_tenths);
  memcpy(p, middle, sizeof middle - 1);
  p = coordinate(p + sizeof middle - 1, longitude_tenths);
  memcpy(p, suffix, sizeof suffix);
  int asked = https_ask(&https, &terms, &request);
  https_wipe(&request, sizeof request);
  return asked;
}

int weather_answer(WeatherAnswer *to)
{
  HttpsAnswer over;
  if (!https_answer(&https, &over)) return 0;
  *to = answer;
  forget();
  to->error = over.error;
  to->ms = over.ms;
  switch (over.state) {
    case HTTPS_NO_NETWORK: to->state = WEATHER_NO_NETWORK; break;
    case HTTPS_NAME_NOT_FOUND: to->state = WEATHER_NAME_NOT_FOUND; break;
    case HTTPS_BLOCKED: to->state = WEATHER_BLOCKED; break;
    case HTTPS_NOT_REACHED: to->state = WEATHER_NOT_REACHED; break;
    case HTTPS_TLS_REFUSED: to->state = WEATHER_TLS_REFUSED; break;
    case HTTPS_BROKEN_OFF: to->state = WEATHER_NOT_UNDERSTOOD; break;
    case HTTPS_REFUSED: case HTTPS_DONE: break; /* take has set it */
  }
  return 1;
}

int weather_idle(void) { return https_idle(&https); }
int weather_withdraw(void) { return https_withdraw(&https); }

int weather_end(void)
{
  if (!https_end(&https)) return 0;
  forget();
  return 1;
}
