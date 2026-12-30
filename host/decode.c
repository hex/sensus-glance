/* SPDX-License-Identifier: MIT */
#include "decode.h"

static int number(const unsigned char *b) { return (int)(b[0] | b[1] << 8 | b[2] << 16 | (unsigned)b[3] << 24); }

/* 0.025 bar each. 0 and 255 are none, and more than 4 bar is no tyre's. A flat tyre is known however little is left in it: the page warns of it */
static Pressure pressure(unsigned char raw)
{
  Pressure p = { 0, 0 };
  if (raw >= 1 && raw <= 160) { p.known = 1; p.millibar = raw * 25; }
  return p;
}

/* 0 is what a car that stands gives; from 100 litres on it is no use of fuel */
static Fuel fuel(const unsigned char *raw)
{
  Fuel f = { 0, 0 };
  int n = number(raw);
  if (n > 0 && n < 1000) { f.known = 1; f.tenths = n; }
  return f;
}

/* 4, 2 and 2 stand for unknown units: the car has not filled in the block yet */
static Range range(const unsigned char *live)
{
  Range r = { 0, 0 };
  if (number(live + 12) == 4 && number(live + 16) == 2 && number(live + 20) == 2) return r;
  r.known = 1;
  r.amount = number(live + 36);
  return r;
}

/* Ten zeros are taken for parts that the car has not filled in: in the one car that was read, no part that was shut gave 0 */
int parts_given(const unsigned char *more)
{
  for (int i = 0; more && i < PARTS; i++) if (more[i]) return 1;
  return 0;
}

void decode(const Blocks *from, Snapshot *to)
{
  static const Range unknown;
  static const Fuel none;
  for (int i = 0; i < TYRES; i++) to->tyre[i] = pressure(from->settings ? from->settings[i] : 255);
  to->fuel_now = from->settings ? fuel(from->settings + TYRES) : none;
  to->fuel_average = from->settings ? fuel(from->settings + TYRES + 4) : none;
  to->range = from->live ? range(from->live) : unknown;
  int light = from->live ? number(from->live) : 0;       /* 0 is what a unit that never fills it in gives */
  to->hour = light == 1 ? HOUR_DAY : light == 2 ? HOUR_NIGHT : HOUR_UNKNOWN;
  int known = parts_given(from->more) && from->shut;
  for (int i = 0; i < PARTS; i++) to->part[i] = !known ? PART_UNKNOWN : from->more[i] == from->shut[i] ? PART_SHUT : PART_OPEN;
}
