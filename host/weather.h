/* SPDX-License-Identifier: MIT */
#pragma once

typedef enum { SKY_CLEAR, SKY_RAIN, SKY_SNOW } Sky;
typedef struct {
  int temperature;
  Sky sky;
  int cloud_cover;
  unsigned time, sunrise[2], sunset[2]; /* UTC Unix seconds */
} Weather;

typedef enum {
  WEATHER_NO_NETWORK, WEATHER_NAME_NOT_FOUND, WEATHER_BLOCKED, WEATHER_NOT_REACHED,
  WEATHER_TLS_REFUSED, WEATHER_HTTP_ERROR, WEATHER_NOT_UNDERSTOOD, WEATHER_ANSWERED
} WeatherState;

typedef struct {
  WeatherState state;
  unsigned error; /* system or BearSSL */
  int status;     /* HTTP, 0 if absent */
  unsigned ms;
  Weather weather;
} WeatherAnswer;

/* Qt thread only. */
int weather_idle(void); /* 1: weather_ask would take a request. 0 also while the lookup of a request that is over has not returned */
int weather_ask(int latitude_tenths, int longitude_tenths);
int weather_answer(WeatherAnswer *to); /* once per completed request */
int weather_withdraw(void); /* 1: the request that is under way has not gone out, never will, and weather_answer has its end soon. 0: it has gone out, or ended by itself */
int weather_end(void); /* cancel and discard, 0 if still ending */
