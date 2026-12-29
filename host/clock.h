/* SPDX-License-Identifier: MIT */
#pragma once
#include <ihu/ihu.h>
typedef struct { WORD year, month, weekday, day, hour, minute, second, ms; } Clock;      /* SYSTEMTIME, in UTC by the unit's clock */
Clock clock_now(void);                                   /* from any thread, as the next */
unsigned clock_seconds(void);                            /* now, since 1970; 0: the unit gives no time that can be one */
