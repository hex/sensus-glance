/* SPDX-License-Identifier: MIT
 * What the sun makes of the hour. No Windows in here. */
#pragma once
#include "decode.h"
#include "weather.h"
Hour sky_hour(const Weather *w, unsigned now);           /* now: seconds since 1970, UTC, as in w */
