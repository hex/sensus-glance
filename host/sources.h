/* SPDX-License-Identifier: MIT
 * Where the car's values come from. sources.c has one row for each source; everything here runs on Qt's thread. */
#pragma once
#include <ihu/ihu.h>
#include "motion.h"
typedef enum { LIVE, MORE, SETTINGS, POSITION, SOURCES } SourceId;
typedef enum {
  UNTRIED,
  WORKS,
  ABSENT,                                                /* not asked in this run, or no more: something of it is missing, the disk took no mark, or no answer came */
  SKIPPED,                                               /* a run before ended while its mark was on the disk */
  ODD                                                    /* its block has not the known size: raw bytes only */
} SourceState;
enum { SETTINGS_BYTES = 12, RAW_TEXT = 220, SAYS_TEXT = 80 };

void sources_begin(void);                                /* once: leaves out those whose mark a run before has left */
int sources_beat(void);                                  /* asks one that is due. 1: a value or a state is another than before */
void sources_ask_now(void);                              /* all that have answered before: what follows is of this moment */
const BYTE *source_block(SourceId id);                   /* the bytes of its known block, or 0 */
void source_raw(SourceId id, wchar_t to[RAW_TEXT]);      /* its raw numbers, each group after the place of its first byte */
Speed source_speed(void);                                /* from POSITION. The position itself stays in sources.c: nobody else gets it */
void sources_end(void);
void source_says(SourceId id, wchar_t to[SAYS_TEXT]);    /* its state in plain words */
