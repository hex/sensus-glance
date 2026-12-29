/* SPDX-License-Identifier: MIT
 * Does the app keep running while another screen is open? A second thread writes down every ten seconds that it lives, in the log and in
 * data\alive, which the next run reads: the unit may end an app without a word. */
#pragma once
#include <ihu/ihu.h>
enum { BEFORE_TEXT = 160 };
void life_begin(wchar_t before[BEFORE_TEXT]);            /* once: how the run before ended, in plain words */
void life_beat(void);                                    /* Qt's thread is there */
void life_call(int open);                                /* Qt's thread goes into a call of the car, or has come back from it */
void life_state(int state);                              /* TILE_COLLAPSED, TILE_HALF or TILE_FULL; may come before life_begin */
const wchar_t *life_state_name(int state);               /* "full screen", as the log and the page say it */
void life_end(void);                                     /* in good order */
