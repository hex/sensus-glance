/* SPDX-License-Identifier: MIT
 * The pictures of one road, unpacked. The package has them as JPEG, qml\run\<road>-<sheet>.jpg, which the unit's Qt most likely does not read; the
 * page gets Windows bitmaps, data\road\<road>-<sheet>.bmp. A thread of its own does the work. The disk keeps four roads at most, and fewer while
 * less than 660 MB of it are free: a road takes some 52 MB, and Homebrew wants 564 MB free for an update of this app from a stick. The road whose
 * first sheet was written first goes first, but never the one that the page has. Everything here is for Qt's thread. */
#pragma once
#include <ihu/ihu.h>
enum { ROAD_NAME = 32 };
typedef struct { wchar_t text[ROAD_NAME]; } RoadName;    /* small letters and dashes, so nothing in it leads out of a folder; "" is no road */
int road_name(const wchar_t *text, int length, RoadName *to);    /* 0: it is no such name, and `to` is "" */
int road_same(const RoadName *a, const RoadName *b);
RoadName road_told(const RoadName *name);                /* its look alone, "comfort" of "comfort-day": all that the log may have of its name. See road_silent */

typedef enum { ROAD_IDLE, ROAD_BUSY, ROAD_READY, ROAD_FAILED, ROAD_STOPPED } RoadState;
int road_unpack(const RoadName *name, const RoadName *page);     /* begins. page: the road that the page has, "" for none: its bitmaps stay. 0: it is busy, or there is no thread */
void road_stop(const RoadName *next);                    /* a busy one ends after the sheet that it has in hand. next: the road that is needed instead, "" for none */
int road_silent(void);                                   /* the last one asked for differs from the one before, or from the next, in the hour or the weather alone. When these change tells the position by the sun, so the log has no line of it but for an error */
int road_written(void);                                  /* how many sheets this run has written so far: those that were there do not count */
RoadState road_state(void);                              /* how it ended, once for each road_unpack, then ROAD_IDLE */
void road_files(const RoadName *name, wchar_t to[320]);  /* for the page: "/HDD3/Qt/0x0000009A/data/road/comfort-day", to which it puts "-<sheet>.bmp" */
