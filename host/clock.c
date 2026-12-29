/* SPDX-License-Identifier: MIT */
#include "clock.h"
#include "core.h"

Clock clock_now(void)
{
  Clock c = { 0 };
  void (*get)(Clock *) = (void (*)(Clock *))core(L"GetSystemTime");
  if (get) get(&c);
  return c;
}

unsigned clock_count(const Clock *c)
{
  static const int DAYS[] = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
  if (c->year < 1970 || c->year > 2099 || !c->month || c->month > 12 || !c->day || c->hour > 23 || c->minute > 59 || c->second > 59) return 0;
  int leap = c->year % 4 == 0;                           /* right for all of these years */
  if (c->day > DAYS[c->month - 1] + (leap && c->month == 2)) return 0;
  unsigned days = (c->year - 1970) * 365 + (c->year - 1969) / 4 + c->day - 1;
  for (int m = 1; m < c->month; m++) days += DAYS[m - 1] + (leap && m == 2);
  return ((days * 24 + c->hour) * 60 + c->minute) * 60 + c->second;
}

unsigned clock_seconds(void)
{
  Clock c = clock_now();
  return clock_count(&c);
}
