/* SPDX-License-Identifier: MIT */
#pragma once
#include <ihu/ihu.h>
typedef struct { WORD year, month, weekday, day, hour, minute, second, ms; } Clock;      /* SYSTEMTIME, in UTC by the unit's clock */
Clock clock_now(void);                                   /* from any thread, as the others */
unsigned clock_count(const Clock *c);                    /* seconds since 1970; 0: it is no time */
unsigned clock_seconds(void);                            /* the same of now */
