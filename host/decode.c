/* SPDX-License-Identifier: MIT */
#include "decode.h"

static int number(const unsigned char *b) { return (int)(b[0] | b[1] << 8 | b[2] << 16 | (unsigned)b[3] << 24); }

/* 0.025 bar each. 255 is none; the bounds, 1 to 4 bar, keep out what is no tyre's either */
static Pressure pressure(unsigned char raw)
{
  Pressure p = { 0, 0 };
  if (raw >= 40 && raw <= 160) { p.known = 1; p.millibar = raw * 25; }
  return p;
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

void decode(const Blocks *from, Snapshot *to)
{
  static const Range unknown;
  for (int i = 0; i < TYRES; i++) to->tyre[i] = pressure(from->tyres ? from->tyres[i] : 255);
  to->range = from->live ? range(from->live) : unknown;
  for (int i = 0; i < PARTS; i++) to->part[i] = !from->more || !from->shut ? PART_UNKNOWN : from->more[i] == from->shut[i] ? PART_SHUT : PART_OPEN;
}
