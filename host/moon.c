/* SPDX-License-Identifier: MIT */
#include "moon.h"

static const double RAD = 3.14159265358979323846 / 180;

static double turn(double degrees)
{
  double a = degrees - 360.0 * (int)(degrees / 360);
  return a < 0 ? a + 360 : a;
}

/* Fold into a quarter turn before taking the series. */
static double sine(double degrees)
{
  double a = turn(degrees);
  if (a > 180) a -= 360;
  if (a > 90) a = 180 - a;
  if (a < -90) a = -180 - a;
  if (a == 90 || a == -90) return a / 90;
  double x = a * RAD, square = x * x, sum = 1;
  for (int i = 16; i >= 2; i -= 2) sum = 1 - square * sum / (i * (i + 1));
  return x * sum;
}

static double cosine(double degrees) { return sine(90 - degrees); }

/* Divide the smaller component by the larger. About the diagonal the
 * tangent of the difference from 45 degrees keeps the series short. */
static double angle(double y, double x)
{
  double a = x < 0 ? -x : x, b = y < 0 ? -y : y;
  if (a == 0 && b == 0) return 0;
  double t = b > a ? a / b : b / a;
  int diagonal = t > 0.414213562373095;
  if (diagonal) t = (t - 1) / (t + 1);
  double sum = 0;
  for (int i = 25; i >= 1; i -= 2) sum = 1.0 / i - t * t * sum;
  double result = (diagonal ? 45 : 0) + t * sum / RAD;
  if (b > a) result = 90 - result;
  if (x < 0) result = 180 - result;
  return y < 0 ? -result : result;
}

/* Scale first so Newton's steps always start with a square in [1, 2]. */
static double length(double x, double y)
{
  if (x < 0) x = -x;
  if (y < 0) y = -y;
  if (x < y) { double swap = x; x = y; y = swap; }
  if (x == 0) return 0;
  double ratio = y / x, square = 1 + ratio * ratio, root = 1;
  for (int i = 0; i < 5; i++) root = (root + square / root) / 2;
  return x * root;
}

typedef struct { double height, direction, phase, tilt; } Angles;

static Angles position(double x, double y, double w, double north, double meridian, double phase)
{
  /* Rotate into the observer's frame directly. This cancels both tangents
   * in the direction and tilt formulas, even at the poles. */
  double s = sine(meridian), c = cosine(meridian);
  double sn = sine(north), cn = cosine(north);
  double near_side = x * c + y * s, east = y * c - x * s;
  double forward = cn * w - sn * near_side, vertical = sn * w + cn * near_side;
  double horizontal = length(east, forward);
  Angles result = { angle(vertical, horizontal) - 0.95 * horizontal, 0, phase, 0 };
  /* At the zenith or nadir there is no preferred direction. */
  if (horizontal > 1e-14) {
    result.direction = angle(east, forward);
    result.tilt = angle(-east * cn, sn - w * vertical);
  }
  return result;
}

static const double LEAN = 23.439;                       /* of the earth's axis */

/* The Astronomical Almanac's short series count the days from noon on 1 January 2000. */
static double days(unsigned now) { return now / 86400.0 - 10957.5; }

/* Where the sun is along its yearly way. */
static double sun_along(double d)
{
  double anomaly = 357.528 + 0.9856003 * d;
  return 280.460 + 0.9856474 * d + 1.915 * sine(anomaly) + 0.020 * sine(2 * anomaly);
}

static double meridian_at(double d, int longitude_tenths) { return 280.46062 + 360.98564737 * d + longitude_tenths / 10.0; }

static Angles sky(unsigned now, int latitude_tenths, int longitude_tenths)
{
  double d = days(now), c = d / 36525;
  double along = 218.32 + 481267.881 * c
    + 6.29 * sine(134.9 + 477198.85 * c) - 1.27 * sine(259.2 - 413335.38 * c)
    + 0.66 * sine(235.7 + 890534.23 * c) + 0.21 * sine(269.9 + 954397.70 * c)
    - 0.19 * sine(357.5 + 35999.05 * c) - 0.11 * sine(186.6 + 966404.05 * c);
  double up = 5.13 * sine(93.3 + 483202.03 * c) + 0.28 * sine(228.2 + 960400.87 * c)
    - 0.28 * sine(318.3 + 6003.18 * c) - 0.17 * sine(217.6 - 407332.20 * c);
  double x = cosine(up) * cosine(along), y = cosine(up) * sine(along);
  return position(x, cosine(LEAN) * y - sine(LEAN) * sine(up), sine(LEAN) * y + cosine(LEAN) * sine(up),
                  latitude_tenths / 10.0, meridian_at(d, longitude_tenths), along - sun_along(d));
}

static int nearest(double degrees) { return (int)(degrees < 0 ? degrees - 0.5 : degrees + 0.5); }

static int bearing(double degrees)
{
  int n = nearest(turn(degrees));
  return n == 360 ? 0 : n;
}

Moon moon_at(unsigned now, int latitude_tenths, int longitude_tenths)
{
  Angles a = sky(now, latitude_tenths, longitude_tenths);
  return (Moon){ nearest(a.height), bearing(a.direction), bearing(a.phase), nearest(a.tilt) };
}

int sun_is_up(unsigned now, int latitude_tenths, int longitude_tenths)
{
  double d = days(now), along = sun_along(d), meridian = meridian_at(d, longitude_tenths), north = latitude_tenths / 10.0;
  double near_side = cosine(along) * cosine(meridian) + cosine(LEAN) * sine(along) * sine(meridian);
  /* Its middle is then 50 minutes of arc below: half its width, and what the air bends. */
  return sine(north) * sine(LEAN) * sine(along) + cosine(north) * near_side > sine(-50 / 60.0);
}
