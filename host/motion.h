/* SPDX-License-Identifier: MIT
 * How fast the car is and which way it goes, from where it was in the last seconds: the car itself gives no speed that is understood. No Windows in here. */
#pragma once
typedef struct { int longitude, latitude; /* in thousandths of an arcsecond */ int second; /* of the day, by the satellites */ } Place;
typedef struct { int known, kmh; } Speed;
typedef struct { int known, degrees; } Heading;           /* 0 is north, 90 east, 359 the last */
enum { PLACES = 4 };                                     /* with a place each second, both are of the last three seconds */
typedef struct { Place at[PLACES]; int count; unsigned came; } Motion;

void motion_add(Motion *m, Place p, unsigned now_ms);    /* now_ms: when it came, by the unit */
Speed motion_speed(const Motion *m, unsigned now_ms);
Heading motion_heading(const Motion *m, unsigned now_ms); /* not known under 5 km/h: the places are not that exact */
