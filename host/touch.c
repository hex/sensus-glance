/* SPDX-License-Identifier: MIT */
#include "touch.h"
#include "life.h"
#include "log.h"
#include "tile.h"

enum { MOST = 100 };                                     /* lines in a run, counted by itself for the open tile, the full screen and the rest */

static void say(const wchar_t *by, const wchar_t *what)
{
  static int lines[3];
  int state = tile_place()->state, *n = &lines[state == TILE_FULL ? 2 : state == TILE_HALF ? 1 : 0];
  if (*n > MOST) return;
  if ((*n)++ == MOST) ihu_log(L"[touch] %s: no more lines of this kind in this run", life_state_name(state));
  else ihu_log(L"[touch] %s%s: %s", life_state_name(state), by, what);
}

void touch_event(int type)
{
  switch (type) {
    case 2: say(L"", L"mouse down"); break;              /* Qt makes a mouse of a finger that nobody took */
    case 3: say(L"", L"mouse up"); break;
    case 4: say(L"", L"mouse down twice"); break;
    case 194: say(L"", L"touch begins"); break;
    case 196: say(L"", L"touch ends"); break;
    case 209: say(L"", L"touch taken back"); break;      /* the unit keeps the finger for itself, as for a swipe */
  }
}

void touch_felt(const wchar_t *what, int length) { (void)length; say(L", the page", what); }
