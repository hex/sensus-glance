/* SPDX-License-Identifier: MIT */
#include "motion.h"

enum { DAY = 86400, FRESH_S = 3, MOST_KMH = 300, TURNS_KMH = 5 };
static const double DEGREE = 3.14159265358979 / 180, METRES = 6371008.8 * 3.14159265358979 / 180 / 3600000;       /* a thousandth of an arcsecond on the ground, going north */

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

/* the metres from the first place to the last */
typedef struct { double north, east; } Way;
static Way way(const Motion *m)
{
  const Place *a = m->at, *b = m->at + m->count - 1;
  Way w = { ((double)b->latitude - a->latitude) * METRES, ((double)b->longitude - a->longitude) * METRES * cosine(a->latitude / 3600000.0 * DEGREE) };
  return w;
}

Speed motion_speed(const Motion *m, unsigned now_ms)
{
  Speed s = { 0, 0 };
  if (m->count < 2 || now_ms - m->came > FRESH_S * 1000) return s;
  Way w = way(m);
  double kmh = 3.6 / seconds(m->at, m->at + m->count - 1), square = (w.north * w.north + w.east * w.east) * kmh * kmh;
  while (s.kmh <= MOST_KMH && (s.kmh + 0.5) * (s.kmh + 0.5) <= square) s.kmh++;
  if (s.kmh > MOST_KMH) s.kmh = 0;                       /* no car's: one of the places is wrong */
  else s.known = 1;
  return s;
}

Heading motion_heading(const Motion *m, unsigned now_ms)
{
  Heading h = { 0, 0 };
  Speed s = motion_speed(m, now_ms);
  if (!s.known || s.kmh < TURNS_KMH) return h;
  Way w = way(m);
  double up = w.north < 0 ? -w.north : w.north, side = w.east < 0 ? -w.east : w.east, most = -1;
  int slant = 0;                                         /* degrees between the way and the line north to south: along itself a way is the longest */
  for (int d = 0; d <= 90; d++) {
    double along = up * cosine(d * DEGREE) + side * cosine((90 - d) * DEGREE);
    if (along > most) { most = along; slant = d; }
  }
  h.known = 1;
  h.degrees = (w.north >= 0 ? w.east >= 0 ? slant : 360 - slant : w.east >= 0 ? 180 - slant : 180 + slant) % 360;
  return h;
}
