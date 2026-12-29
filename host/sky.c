/* SPDX-License-Identifier: MIT */
#include "sky.h"

enum { LOW_S = 30 * 60 };                                /* so long before and after it rises or sets, the sun is low */

static int close_to(unsigned a, unsigned b) { return (a > b ? a - b : b - a) < LOW_S; }

Hour sky_hour(const Weather *w, unsigned now)
{
  Hour hour = HOUR_NIGHT;
  for (int day = 0; day < 2; day++) {
    if (close_to(now, w->sunrise[day]) || close_to(now, w->sunset[day])) return HOUR_DUSK;
    if (now > w->sunrise[day] && now < w->sunset[day]) hour = HOUR_DAY;
  }
  return hour;
}
