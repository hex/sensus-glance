/* SPDX-License-Identifier: MIT
 * How fast the car is, from where it was in the last seconds: the car itself gives no speed that is understood. No Windows in here. */
#pragma once
typedef struct { int longitude, latitude; /* in thousandths of an arcsecond */ int second; /* of the day, by the satellites */ } Place;
typedef struct { int known, kmh; } Speed;
enum { PLACES = 4 };                                     /* with a place each second, the speed is that of the last three seconds */
typedef struct { Place at[PLACES]; int count; unsigned came; } Motion;

void motion_add(Motion *m, Place p, unsigned now_ms);    /* now_ms: when it came, by the unit */
Speed motion_speed(const Motion *m, unsigned now_ms);
