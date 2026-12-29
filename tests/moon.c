/* SPDX-License-Identifier: MIT */
/* Failure cases:
 * - Wrong epoch, units, longitude sign, axes, quadrant, phase or parallax.
 * - Precision lost on long turns, negative remainders, rounding to 360.
 * - Division by zero at a pole, at zenith or nadir, or on an axis.
 * - Overflow at either end of unsigned time or signed coordinates.
 * - A new moon mistaken for full, or a wrap missed between two samples.
 * - Parallax mistaken for declination, or a civil day for a lunar day.
 * - Unbounded iteration or a dependency on a missing CE math routine.
 */

#include "moon.h"
#include <assert.h>
#include <limits.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

/* Exercise the private arithmetic without exporting it from the app.
 * All public calls below go to the separately linked module. */
#define moon_at test_copy_moon_at
#define sun_is_up test_copy_sun_is_up
#include "../host/moon.c"
#undef sun_is_up
#undef moon_at

enum { DAY = 86400, AUGUST = 1786556753, MARCH = 1772537617, DECEMBER = 1798075680 };

static void check_math(void)
{
  double rad = acos(-1) / 180;
  for (int i = -18000; i <= 18000; i++) {
    double a = i / 100.0;
    for (int k = -1; k <= 1; k++) {
      double degrees = a + k * 14400000.0;
      assert(fabs(sine(degrees) - sin(degrees * rad)) < 0.01 * rad);
      assert(fabs(cosine(degrees) - cos(degrees * rad)) < 0.01 * rad);
    }
    double x = cos(a * rad), y = sin(a * rad);
    assert(fabs(angle(y, x) - atan2(y, x) / rad) < 0.01);
    assert(fabs(angle(y * 1e-16, x * 1e-16) - atan2(y, x) / rad) < 0.01);
  }
  assert(angle(0, 0) == 0 && angle(0, -1) == 180);
  assert(bearing(-0.49) == 0 && bearing(359.5) == 0 && bearing(-360.6) == 359);
  puts("PASS trigonometry against libm and angle wrap");
}

static void eclipses(void)
{
  Moon m = moon_at(AUGUST, 652, -252);  /* 12 August 2026, 17:45:53 UTC */
  printf("August eclipse: height %d, direction %d, phase %d, tilt %d degrees\n",
         m.height, m.direction, m.phase, m.tilt);
  assert(abs(m.height - 26) <= 1 && abs(m.direction - 248) <= 1);
  assert(m.phase <= 1 || m.phase >= 359);
  assert(abs(moon_at(MARCH, 0, 0).phase - 180) <= 1);     /* 3 March 2026, 11:33:37 */
  assert(abs(moon_at(DECEMBER, 0, 0).phase - 180) <= 1);  /* 24 December 2026, 01:28 */

  /* Look for the next new moon, without assuming when it happens. */
  double previous = turn(sky(AUGUST, 0, 0).phase);
  int first_quarter = 0;
  for (int minute = 1; minute <= 31 * 1440; minute++) {
    double phase = turn(sky(AUGUST + minute * 60, 0, 0).phase);
    if (previous < 90 && phase >= 90) first_quarter = 1;
    if (first_quarter && previous > 359 && phase < 1) {
      double days = minute / 1440.0;
      assert(days >= 29.27 && days <= 29.83);
      printf("PASS full moons and next new moon at %.3f days\n", days);
      return;
    }
    previous = phase;
  }
  assert(0 && "no new moon");
}

static void equator(unsigned midnight, int rises, int sets)
{
  int previous = moon_at(midnight, 0, 0).height;
  int up = 0, down = 0;
  for (int minute = 1; minute <= 1440; minute++) {
    int h = moon_at(midnight + minute * 60, 0, 0).height;
    if (previous < 0 && h >= 0) up++;
    if (previous >= 0 && h < 0) down++;
    previous = h;
  }
  assert(up == rises && down == sets);
}

static void extremes(void)
{
  for (unsigned day = 0; day <= UINT_MAX / DAY; day++) {
    double north = sky(day * DAY, 900, 0).height, south = sky(day * DAY, -900, 0).height;
    /* The same downward parallax at both poles cancels in the difference. */
    assert(fabs((north - south) / 2) <= 28.8);
    assert(north + south < 0);
  }
  double south = sky(1767312000, -900, 0).height;  /* 2 January 2026 */
  assert(south < -28.8);
  printf("South Pole on 2 January 2026: %.3f degrees including parallax\n", south);
  equator(1786492800, 1, 1); /* 12 August */
  equator(1768003200, 0, 1); /* 10 January has no moonrise at Greenwich longitude */
  Angles zenith = position(1, 0, 0, 0, 0, 0), nadir = position(-1, 0, 0, 0, 0, 0);
  assert(zenith.height == 90 && zenith.direction == 0 && zenith.tilt == 0);
  assert(nadir.height == -90 && nadir.direction == 0 && nadir.tilt == 0);
  assert(position(0, 1, 0, 0, 0, 0).tilt == -90);
  assert(position(0, -1, 0, 0, 0, 0).tilt == 90);
  const unsigned times[] = { 0, 1, 946728000, AUGUST, UINT_MAX };
  const int coords[] = { INT_MIN, -1800, -900, -899, 0, 899, 900, 1800, INT_MAX };
  for (unsigned i = 0; i < sizeof times / sizeof *times; i++)
    for (unsigned j = 0; j < sizeof coords / sizeof *coords; j++)
      for (unsigned k = 0; k < sizeof coords / sizeof *coords; k++) {
        Moon m = moon_at(times[i], coords[j], coords[k]);
        assert(m.height >= -90 && m.height <= 90 && m.direction >= 0 && m.direction < 360);
        assert(m.phase >= 0 && m.phase < 360 && m.tilt >= -180 && m.tilt <= 180);
      }
  puts("PASS poles, equator, zenith, nadir and input limits");
}

int main(void)
{
  check_math();
  eclipses();
  extremes();
  return 0;
}
