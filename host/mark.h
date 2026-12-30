/* SPDX-License-Identifier: MIT
 * A mark on the disk, data\asking-<name>, stands while the app does something that may end it, and goes when that has come to a good end. One that a
 * run of this version finds at its start tells what the run before was doing when it ended. It has the version, and a '+' if the run before that one had ended so too. Everything here runs on Qt's thread. */
#pragma once
#include <ihu/ihu.h>
int mark_ends(const wchar_t *name);                      /* how many runs of this version in a row have ended under it: 0, 1, or 2 for all from two on */
int mark_put(const wchar_t *name, int again);            /* again: the run before has ended under it too. 0: the disk does not take it, and nothing of it is there */
void mark_drop(const wchar_t *name);                     /* name: a text that stays where it is */
void marks_again(void);                                  /* now and then: those that the disk has not deleted yet */
