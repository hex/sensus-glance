/* SPDX-License-Identifier: MIT */
#pragma once

/* Whole degrees. Height above the horizon (-90 to 90), direction clockwise
 * from north (0 to 359), phase from new through first quarter at 90 and full
 * at 180 (0 to 359), tilt of north to the left (-180 to 180). */
typedef struct { int height, direction, phase, tilt; } Moon;

/* UTC seconds since 1970. North and east are positive. */
Moon moon_at(unsigned now, int latitude_tenths, int longitude_tenths);

/* 1: the upper edge of the sun is above the horizon, as almanacs count its rise. */
int sun_is_up(unsigned now, int latitude_tenths, int longitude_tenths);
