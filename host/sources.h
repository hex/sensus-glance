/* SPDX-License-Identifier: MIT
 * Where the car's values come from. sources.c has one row for each source; everything here runs on Qt's thread. */
#pragma once
#include <ihu/ihu.h>
#include "moon.h"
#include "motion.h"
#include "road.h"
#include "sky.h"
#include "weather.h"
typedef enum { LIVE, MORE, SETTINGS, PROFILE, POSITION, MOTION, WEATHER, PACKS, SOURCES } SourceId;
typedef enum {
  UNTRIED,
  WORKS,
  ABSENT,                                                /* not asked in this run, or no more: something of it is missing, the disk took no mark, or no answer came */
  SKIPPED,                                               /* a run before ended while its mark was on the disk */
  ODD                                                    /* its block has not the known size: raw bytes only */
} SourceState;
typedef enum {
  VEHICLE_TYPE, ENGINE_CODE, PROPULSION, GEARBOX_CODE, HEAD_UNIT, AUDIO_SYSTEM,
  STEERING, INSTRUMENT, HEAD_UP, TELEMATICS, MODEL_YEAR, PROFILE_FIELDS
} ProfileField;
int source_profile(ProfileField field);                   /* raw equipment code or calendar year, -1 if unavailable */
enum { RAW_TEXT = 220, SAYS_TEXT = 80 };

void sources_begin(void);                                /* once: leaves out those whose mark a run before has left */
int sources_beat(void);                                  /* asks one that is due. 1: a value or a state is another than before */
void sources_ask_now(void);                              /* all that have answered before: what follows is of this moment */
int sources_tried(void);                                 /* no first call of the car is due or under way, but for what MOTION waits for, and nothing of PACKS */
const BYTE *source_block(SourceId id);                   /* the bytes of its known block, or 0 */
void source_raw(SourceId id, wchar_t to[RAW_TEXT]);      /* its raw numbers, each group after the place of its first byte */
Speed source_speed(void);                                /* this and the next are from POSITION, or from MOTION once that has fitted it, and its 0 before that. The position itself stays in sources.c: nobody else gets it. Not for the log */
Heading source_heading(void);
int source_moon(Moon *to);                               /* where it stands now, seen from the car; 0: the car has not said where it is. Not for the log: it tells the position to some hundred kilometres */
Hour source_hour(void);                                  /* by the sun, seen from the car; HOUR_UNKNOWN: the car has not said where it is */
int source_ask_weather(void);                            /* asks for it if it is time, and the car has said where it is. 1: its state is another than before */
int source_ask_packs(const RoadName *wanted, const RoadName *ahead, int trial);  /* asks for the next pack of pictures if it is time, on the screen or not: packs.h. trial: something of the scenery is under a mark, so the first request of the run waits. 1: its state is another than before */
const Weather *source_weather(unsigned *now);            /* 0: not known, or more than two hours old. now: seconds since 1970, by the answer's own time */
void sources_hidden(void);                               /* the page has left the screen: a request for the weather that has not gone out yet never does. One that has goes on, and its answer counts */
void sources_end(void);
void source_says(SourceId id, wchar_t to[SAYS_TEXT]);    /* its state in plain words */
