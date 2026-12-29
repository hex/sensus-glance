/* SPDX-License-Identifier: MIT */
#pragma once
#include "weather.h"

enum { WEATHER_LIMIT = 8192 };
int weather_parse(const unsigned char *body, unsigned length, Weather *to);
/* 0 needs more bytes. A complete chunked body is unpacked in place. */
int weather_http(unsigned char *data, unsigned length, WeatherAnswer *to);
