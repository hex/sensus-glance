/* SPDX-License-Identifier: MIT
 * What the sun makes of the hour. No Windows in here. */
#pragma once
#include "decode.h"
#include "weather.h"
Hour sky_hour(const Weather *w, unsigned now);           /* now: seconds since 1970, UTC, as in w */
Hour sun_hour(unsigned now, int latitude_tenths, int longitude_tenths);          /* the same without the weather's times: worked out for that place */
