/* SPDX-License-Identifier: MIT
 * How much the page may show: 0 no pictures, 1 still ones, 2 the moving road too (main.qml's scenery). Nobody knows how much of it a unit bears,
 * so the page gets one step after the other, each on trial: scenery.c. All of it runs on Qt's thread. */
#pragma once
#include <ihu/ihu.h>
void scenery_begin(void);                                /* once: a step that a run before has ended under is left out, and those above it */
int scenery_beat(int moves);                             /* every 20 ms; moves: the car is known to move. 1: it has just looked, the page is on the screen, and no step is on trial */
int scenery_tries(void);                                 /* a step is on trial, or a road is being unpacked: there is a mark on the disk for it */
void scenery_shown(int shown);                           /* the tile has come to the screen, or left it */
void scenery_frame(void);                                /* Qt has put a frame on the screen */
void scenery_want(const wchar_t *road, int length);      /* the page needs this road's sheets; "" when it needs none */
void scenery_ahead(const wchar_t *road, int length);     /* the next drive needs this road's sheets; "" while the page cannot say which */
void scenery_stands(int much);                           /* so much of what it was given the page has on the screen now: 0, 1 or 2 */
void scenery_end(void);                                  /* the app is closed in good order */
