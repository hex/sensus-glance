/* SPDX-License-Identifier: MIT
 * Which touches reach the app, for the log: those that the window gets, and what on the page took them. A tap that leaves no line
 * never came to the app; one with a line of the window and none of the page was lost between the two. */
#pragma once
#include <ihu/ihu.h>
void touch_event(int type);                              /* every event of the window, by QEvent's number: most are no touch, and leave no line */
void touch_felt(const wchar_t *what, int length);        /* host/page.def: what on the page has the finger */
