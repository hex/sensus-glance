/* SPDX-License-Identifier: MIT
 * The names of roads: the look, a dash, and the hour with the weather, "comfort-rainday". The page says which one it needs, and the list of the pictures which pack has its sheets. */
#pragma once
#include <ihu/ihu.h>
enum { ROAD_NAME = 32 };
typedef struct { wchar_t text[ROAD_NAME]; } RoadName;    /* small letters and dashes; "" is no road */
int road_name(const wchar_t *text, int length, RoadName *to);    /* 0: it is no such name, and `to` is "" */
int road_same(const RoadName *a, const RoadName *b);
RoadName road_told(const RoadName *name);                /* its look alone, "comfort" of "comfort-day": all that the log may have of its name. See road_silent */
int road_silent(const RoadName *before, const RoadName *now);    /* they differ in the hour or the weather alone. When these change tells the position by the sun, so the log has no line of it */
void road_leftovers(void);                               /* once, on Qt's thread: what versions up to 2026.12.5 have left in data\ goes, up to 210 MB of unpacked roads, for an update of the app copies all of data\. A thread of its own does the work, and what it has not done when the app ends the next start does */
