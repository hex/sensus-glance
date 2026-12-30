/* SPDX-License-Identifier: MIT
 * What the car's raw bytes mean, as far as anybody knows: raw blocks in, values out that are each known or not. All of it was read in one
 * IHU 3.0, but for the hour. No Windows in here: tests/run.py builds this file for the PC. */
#pragma once
enum { LIVE_BYTES = 40, MORE_BYTES = 14, SETTINGS_BYTES = 12, TYRES = 4, PARTS = 10 };      /* PARTS: the first bytes of MORE, and all of data\shut */

typedef struct { int known, millibar; } Pressure;
typedef struct { int known, tenths; } Fuel;                             /* of a litre for 100 km */
typedef struct { int known, amount; } Range;                            /* the car does not say in which unit */
typedef enum { HOUR_UNKNOWN, HOUR_DAY, HOUR_NIGHT, HOUR_DUSK } Hour;    /* by the first number of LIVE, which knows no dusk. In one IHU 3.2 it was 1 by day and 2 in a garage */
typedef enum { PART_UNKNOWN, PART_SHUT, PART_OPEN } Part;               /* four doors, the tailgate, four windows, the roof */

/* 0 for a block that the car does not give, or not in its known size */
typedef struct { const unsigned char *live, *more, *settings, *shut; } Blocks;    /* settings: the tyres, then the fuel in the last kilometre, which the car calls now, and on average. shut: what MORE began with when all was shut */
typedef struct { Pressure tyre[TYRES]; Fuel fuel_now, fuel_average; Range range; Hour hour; Part part[PARTS]; } Snapshot;

void decode(const Blocks *from, Snapshot *to);
int parts_given(const unsigned char *more);                             /* 0 for no block too */
