/* SPDX-License-Identifier: MIT */
#include "motion.h"

enum { DAY = 86400, FRESH_S = 3, MOST_KMH = 300 };
static const double METRES = 6371008.8 * 3.14159265358979 / 180 / 3600000;       /* a thousandth of an arcsecond on the ground, going north */

static int seconds(const Place *from, const Place *to) { return (to->second - from->second + DAY) % DAY; }

/* CE has no mathematics library. To 90 degrees either way this is good to a millionth */
static double cosine(double x)
{
  double s = x * x;
  return 1 - s / 2 * (1 - s / 12 * (1 - s / 30 * (1 - s / 56 * (1 - s / 90 * (1 - s / 132)))));
}

void motion_add(Motion *m, Place p, unsigned now_ms)
{
  if (m->count) {
    int gap = seconds(&m->at[m->count - 1], &p);
    if (!gap) return;
    if (gap > FRESH_S) m->count = 0;
  }
  if (m->count == PLACES) {
    for (int i = 1; i < PLACES; i++) m->at[i - 1] = m->at[i];
    m->count--;
  }
  m->at[m->count++] = p;
  m->came = now_ms;
}

Speed motion_speed(const Motion *m, unsigned now_ms)
{
  Speed s = { 0, 0 };
  if (m->count < 2 || now_ms - m->came > FRESH_S * 1000) return s;
  const Place *a = m->at, *b = m->at + m->count - 1;
  double north = ((double)b->latitude - a->latitude) * METRES;
  double east = ((double)b->longitude - a->longitude) * METRES * cosine(a->latitude / 3600000.0 * 3.14159265358979 / 180);
  double kmh = 3.6 / seconds(a, b), square = (north * north + east * east) * kmh * kmh;
  while (s.kmh <= MOST_KMH && (s.kmh + 0.5) * (s.kmh + 0.5) <= square) s.kmh++;
  if (s.kmh > MOST_KMH) s.kmh = 0;                       /* no car's: one of the places is wrong */
  else s.known = 1;
  return s;
}
