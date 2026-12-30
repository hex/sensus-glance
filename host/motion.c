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

int motion_add(Motion *m, Place p, unsigned now_ms)
{
  if (m->count) {
    int gap = seconds(&m->at[m->count - 1], &p);
    if (!gap) return 0;
    if (gap > FRESH_S) m->count = 0;
  }
  if (m->count == PLACES) {
    for (int i = 1; i < PLACES; i++) m->at[i - 1] = m->at[i];
    m->count--;
  }
  m->at[m->count++] = p;
  m->came = now_ms;
  return 1;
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

/* ---- the car's own numbers ---- */

enum { WEIGHS_KMH = 20, ROW = 5, STEADY_S = 6 };         /* slower than that all units look alike. ROW: places, one a second */

/* The way. A place comes up to three seconds late and its speed is that of three more, so the places are up to 4.5 s behind the car's numbers: at 180 km/h that is 225 m, at the
 * beginning of the way or at its end, and no more however long the way is. After 1500 m by the places a number in km/h is within these bounds, also when it shows a sixteenth less
 * or an eighth more than the car drives. One in miles is 62 % of it: 1072 m at the most, where 1181 are the least. Knots and metres a second are less, tenths and hundredths ten
 * and a hundred times as much */
enum { WAY_M = 1500, EDGE_M = 225, LATE_MS = 4500 };

static int size(int n) { return n < 0 ? -n : n; }
static int between(int a, int b) { return 180 - size(180 - size(a - b)); }                 /* two directions */

int told_comes(const Told *t, unsigned now_ms) { return now_ms - t->came <= FRESH_S * 1000; }
int told_counts(const Told *t, unsigned now_ms) { return t->believed && told_comes(t, now_ms); }

static void way_begins(Told *t) { t->own_m = t->places_m = 0; t->turns = t->along = 0; }

Fit told_fit(const Told *t)
{
  Fit f = { t->places_m >= WAY_M, 0, 0, t->along * 2 > t->turns };
  if (!f.known) return f;
  f.percent = (int)(t->own_m * 100 / t->places_m + 0.5);
  f.length = t->own_m * 16 >= t->places_m * 15 - 16 * EDGE_M && t->own_m * 8 <= t->places_m * 9 + 8 * EDGE_M;
  return f;
}

/* One more place for the way. Neither sum goes on alone: a pause of either begins both again. While the car's number has been 0 for longer than the places are behind, and they
 * do not say that it drives, both stand, and the jumps of a parked car's places do not count */
static void way_goes(Told *t, const Motion *m, Speed s, Heading h, unsigned now_ms)
{
  if (!s.known) { way_begins(t); return; }
  if (!t->kmh && now_ms - t->stood >= LATE_MS && t->drives < ROW) return;
  t->places_m += s.kmh * seconds(m->at + m->count - 2, m->at + m->count - 1) / 3.6;
  if (!h.known) return;
  t->turns++;
  t->along += between(t->degrees, h.degrees) <= 30;
}

void told_add(Told *t, unsigned both, unsigned now_ms)
{
  int kmh = both >> 16, tenths = both & 0xffff;
  if (kmh > MOST_KMH || tenths > 3600) return;           /* no car's */
  int comes = told_comes(t, now_ms);
  if (comes) t->own_m += (t->kmh + kmh) * (double)(now_ms - t->came) / 7200;               /* the mean of the two numbers, for the time between them */
  else way_begins(t);
  if (kmh || t->kmh || !comes) t->stood = now_ms;
  if (kmh) t->moved = 1;
  t->kmh = kmh;
  t->degrees = (tenths + 5) / 10 % 360;
  if (!told_comes(t, now_ms) || size(kmh - t->steady_kmh) * 16 > kmh || between(t->degrees, t->steady_degrees) > 10) {
    t->steady_kmh = kmh;
    t->steady_degrees = t->degrees;
    t->steady = now_ms;
  }
  t->came = now_ms;
}

/* Believed after five places that it fits: to an eighth of the speed and to 20 degrees. No more after five in a row that say something else: by a quarter, which is less than what
 * lies between km/h and miles, or by 30 degrees. A place has a say only when the car's number has stayed about the same for six seconds: the places come up to three seconds late,
 * and their speed is that of three more, so while the car brakes, drives off or turns the two differ, or meet by chance.
 * Believed as well once its way fits that of the places, see WAY_M: over a way that long the delay no longer counts, so this needs no steady speed */
void told_weigh(Told *t, const Motion *m, unsigned now_ms)
{
  Speed s = motion_speed(m, now_ms);
  Heading h = motion_heading(m, now_ms);
  if (!told_comes(t, now_ms)) {
    way_begins(t);
    t->drives = 0;
    if (s.kmh >= TURNS_KMH && now_ms - t->came >= STEADY_S * 1000) t->kmh = s.kmh;         /* it has driven off since: told_speed asks whether it stands */
    return;
  }
  t->drives = !t->kmh && s.known && s.kmh >= WEIGHS_KMH ? t->drives + 1 : 0;
  way_goes(t, m, s, h, now_ms);
  Fit f = told_fit(t);
  if (!t->believed && f.known && f.length && f.direction) { t->believed = 1; t->row = 0; }
  int far = size(t->kmh - s.kmh), most = t->kmh > s.kmh ? t->kmh : s.kmh, turned = h.known ? between(t->degrees, h.degrees) : 0;
  if (!s.known || now_ms - t->steady < STEADY_S * 1000) return;
  if (most < WEIGHS_KMH) {                               /* both slow: nothing against it. The places of a parked car jump now and then, and must not add up over hours */
    if (t->believed) t->row = 0;
    return;
  }
  int against = t->believed ? far * 4 > most || turned > 30 : far * 8 <= most && turned <= 20;
  t->row = against ? t->row + 1 : 0;
  if (t->row < ROW) return;
  t->believed = !t->believed;
  t->row = 0;
  if (!t->believed) way_begins(t);                       /* or the way that fitted would have it believed again at the next place */
}

/* Its 0 before it is believed: 0 is 0 in every unit. Not from one that has never said another number, and not while the places say that the car drives */
static int stands(const Told *t, unsigned now_ms) { return t->moved && !t->kmh && told_comes(t, now_ms) && t->drives < ROW; }

Speed told_speed(const Told *t, const Motion *m, unsigned now_ms)
{
  if (told_counts(t, now_ms)) return (Speed){ 1, t->kmh };
  if (stands(t, now_ms)) return (Speed){ 1, 0 };
  Speed s = motion_speed(m, now_ms);
  if (t->believed && !t->kmh) s.kmh = 0;                 /* the last it said was that it stands. The places come late, and those of a car that stands wander: told_weigh says when it drives */
  return s;
}

Heading told_heading(const Told *t, const Motion *m, unsigned now_ms)
{
  if (told_counts(t, now_ms)) return (Heading){ 1, t->degrees };
  if ((t->believed && !t->kmh) || stands(t, now_ms)) return (Heading){ 0, 0 };            /* it stands, as for told_speed */
  return motion_heading(m, now_ms);
}
