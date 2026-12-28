/* SPDX-License-Identifier: MIT
 * What the car's raw bytes mean, as far as anybody knows: raw blocks in, values out that are each known or not. All of it was read in one
 * IHU 3.0. No Windows in here: tests/run.py builds this file for the PC. */
#pragma once
enum { LIVE_BYTES = 40, MORE_BYTES = 14, TYRES = 4, PARTS = 10 };      /* PARTS: the first bytes of MORE, and all of data\shut */

typedef struct { int known, millibar; } Pressure;
typedef struct { int known, amount; } Range;                            /* the car does not say in which unit */
typedef enum { PART_UNKNOWN, PART_SHUT, PART_OPEN } Part;               /* four doors, the tailgate, four windows, the roof */

/* 0 for a block that the car does not give, or not in its known size */
typedef struct { const unsigned char *live, *more, *tyres, *shut; } Blocks;    /* shut: what MORE began with when all was shut */
typedef struct { Pressure tyre[TYRES]; Range range; Part part[PARTS]; } Snapshot;

void decode(const Blocks *from, Snapshot *to);
int parts_given(const unsigned char *more);                             /* 0 for no block too */
