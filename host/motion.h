/* SPDX-License-Identifier: MIT
 * How fast the car is and which way it goes, from where it was in the last seconds; and by the car's own numbers, once those have fitted that. No Windows in here. */
#pragma once
typedef struct { int longitude, latitude; /* in thousandths of an arcsecond */ int second; /* of the day, by the satellites */ } Place;
typedef struct { int known, kmh; } Speed;
typedef struct { int known, degrees; } Heading;           /* 0 is north, 90 east, 359 the last */
enum { PLACES = 4 };                                     /* with a place each second, both are of the last three seconds */
typedef struct { Place at[PLACES]; int count; unsigned came; } Motion;

int motion_add(Motion *m, Place p, unsigned now_ms);     /* now_ms: when it came, by the unit. 0: it is of the same second as the last one, and dropped */
Speed motion_speed(const Motion *m, unsigned now_ms);
Heading motion_heading(const Motion *m, unsigned now_ms); /* not known under 5 km/h: the places are not that exact */

/* What the car says itself. That it means km/h and tenths of a degree was read in the unit's code and never seen in a car, so the places judge it */
typedef struct {
  int kmh, degrees;
  unsigned came;
  int believed, row;                                     /* row: of places that speak against believed */
  int steady_kmh, steady_degrees;
  unsigned steady;                                       /* since when kmh and degrees have been about these */
  unsigned stood;                                        /* since when it says 0 */
  int drives;                                            /* places in a row at 20 km/h or more while it says 0 */
  double own_m, places_m;                                /* how far the car went by its numbers and by the places, since both have come without a pause */
  int turns, along;                                      /* places with a heading since then, and those of them that its direction fitted */
  int moved;                                             /* it has said another number than 0: a unit that never fills it in says 0 for ever */
} Told;
typedef struct { int known, percent, length, direction; } Fit;       /* known: the way is long enough to tell. percent: its way, of the position's. length, direction: they fit */

void told_add(Told *t, unsigned both, unsigned now_ms);  /* both: the speed in the upper half, the direction in the lower */
void told_weigh(Told *t, const Motion *m, unsigned now_ms); /* after each place that motion_add took */
int told_comes(const Told *t, unsigned now_ms);          /* a number that a car can have came in the last three seconds */
int told_counts(const Told *t, unsigned now_ms);         /* and it is believed: the next two give the car's own */
Speed told_speed(const Told *t, const Motion *m, unsigned now_ms); /* the car's own while it counts, and its 0 before that, else by the places */
Heading told_heading(const Told *t, const Motion *m, unsigned now_ms); /* the car's own while it counts, also while it stands; else by the places, not known under 5 km/h, and none beside a 0 that is not believed yet */
Fit told_fit(const Told *t);                             /* how its way compares with the position's. Its percent is for the log: it tells neither of the ways */
