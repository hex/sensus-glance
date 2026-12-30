/* SPDX-License-Identifier: MIT
 * The page gets the pictures first, and once they have stood, the road: 10 s on the screen in this run. Until then a mark on the disk says that they
 * are on trial (mark.h), from before the page has them. The page says when they are there: the time that it loads them does not count. The mark goes too
 * when the page gives them back, because it is hidden, the car has stopped or the memory is short: an app that ends then did not end of them. If the page
 * gets them again in the same run, the mark still says that the run before has ended under it: only a good end clears that. Whoever finds at the start that two runs in a row have ended under a mark leaves that
 * step out for as long as this version is installed; one such end may be the car that was switched off.
 * The pictures come from packs on the disk (packs.h): the page gets none before all still ones are there, and a road only with its own pack.
 * The road is on trial from when the page may have its sheets, not from step 2 on: that step only lets the page ask for one. */
#include "scenery.h"
#include "core.h"
#include "log.h"
#include "mark.h"
#include "packs.h"
#include "provider.h"
#include "sources.h"
#include "tile.h"

enum { NOTHING, PICTURES, ROAD, STEPS };                 /* main.qml's scenery */
enum { LOOK_MS = 200, HELD_MS = 1000, STOOD_MS = 10000, FRAMES_MS = 10000, AGAIN_MS = 60000, SETTLE_MS = 3000 };
enum { UP_BELOW = 70, BACK_FROM = 85 };                  /* % of the unit's memory in use */

typedef struct {
  const wchar_t *mark, *name;
  int marked;                                            /* its mark is on the disk */
  int again;                                             /* the run before has ended under it, and this one has not come to a good end of it yet */
  DWORD seen;                                            /* ms that it was on the screen in this run */
} Trial;
static Trial trial[STEPS] = { [PICTURES] = { L"pictures", L"The pictures" }, [ROAD] = { L"road", L"The moving road" } };
static int step, most = ROAD;                            /* what the page has; the highest that this run may give it */
static int backed;                                       /* the last change was a step back for want of memory */
static DWORD changed_at;                                 /* then the page got its step. The memory in use shows what a step takes or frees only some time after it */

static RoadName wanted, given;                           /* by the page; to the page */
static int waited;                                       /* the page has waited for the pack of a road. When that road comes tells how long the pack took, with that its size, and with that its hour (packs.c): from then on this run's log has no line of the moving road */
static int on_screen;                                    /* what of it the page has there: a step. It needs some time to load what it was given */
static int frames, counted;                              /* since the last look; in moving_ms */
static DWORD moving_ms;

/* ---- the unit's memory ---- */

typedef struct { int percent, megabytes; } Memory;       /* percent -1: not known */
static Memory memory_now(void)
{
  struct { DWORD size, percent, total, free, page_total, page_free, own_total, own_free; } s = { sizeof s };
  void (*get)(void *) = (void (*)(void *))core(L"GlobalMemoryStatus");
  if (!get) return (Memory){ -1, 0 };
  get(&s);
  return (Memory){ (int)s.percent, (int)(s.total >> 20) };
}
#define IN_USE L"memory in use %d %% of %d MB"

/* ---- trials ---- */

static int stood(const Trial *t) { return t->seen >= STOOD_MS; }

static int trial_begin(Trial *t)                         /* 0: the disk takes no mark */
{
  if (!stood(t) && !t->marked) t->marked = mark_put(t->mark, t->again);
  return stood(t) || t->marked;
}

static void trial_end(Trial *t)
{
  if (t->marked) mark_drop(t->mark);
  t->marked = 0;
}

static void trial_good(Trial *t)
{
  t->again = 0;
  trial_end(t);
}

static int trial_ends(Trial *t)                          /* once, at the start: how many runs in a row have ended under it */
{
  int ends = mark_ends(t->mark);
  t->again = ends > 0;
  return ends;
}

static void on_the_screen(Trial *t, DWORD ms, Memory m)
{
  if (stood(t)) return;
  t->seen += ms;
  if (!stood(t)) return;
  trial_good(t);
  if (t != trial + ROAD || !waited) ihu_log(L"[scenery] %s: 10 s on the screen, " IN_USE, t->name, m.percent, m.megabytes);
}

static void leave_out(int s, const wchar_t *why)
{
  if (most >= s) most = s - 1;
  ihu_log(L"[scenery] %s: left out, %s", trial[s].name, why);
}

/* ---- what the page has ---- */

static void give(int s) { tile_set("scenery", step = s); changed_at = GetTickCount(); }

static void road_back(void)
{
  static const RoadName none;
  if (given.text[0]) tile_set_text("roadThere", L"", 0);
  given = none;
}

static void back(Memory m)
{
  if (step == ROAD) road_back();
  else trial_end(trial + PICTURES);
  give(step - 1);
  backed = 1;
  ihu_log(L"[scenery] Back to step %d: " IN_USE, step, m.percent, m.megabytes);
}

static void up(Memory m)
{
  static int waits;                                      /* the step that waits for memory, once it is said */
  int next = step + 1;
  if (next > most || (step && !stood(trial + step)) || !sources_tried()) return;      /* an app that ends in a first call of the car would leave the pictures' mark too */
  if (next == PICTURES && !(provider_there() && packs_stills_there())) return;
  if (backed && GetTickCount() - changed_at < AGAIN_MS) return;
  if (m.percent < 0 || m.percent >= UP_BELOW) {
    if (waits != next) ihu_log(L"[scenery] Step %d waits: " IN_USE, next, m.percent, m.megabytes);
    waits = next;
    return;
  }
  if (next == PICTURES && !trial_begin(trial + PICTURES)) { leave_out(PICTURES, L"the disk takes no mark"); return; }
  waits = backed = 0;
  ihu_log(L"[scenery] Up to step %d: " IN_USE, next, m.percent, m.megabytes);
  give(next);
}

/* ---- the road that the page wants ---- */

static void no_mark(void)
{
  leave_out(ROAD, L"the disk takes no mark");
  if (step == ROAD) give(PICTURES);
}

static void road_look(int shown, Memory m)
{
  static RoadName before;                                /* the one that the page got last */
  int wants = shown && step == ROAD && wanted.text[0];
  if (given.text[0] && (!packs_road_there(&given) || (wants && !road_same(&given, &wanted)))) road_back();       /* its pack was damaged and is gone, or it is another's turn */
  if (!given.text[0]) trial_end(trial + ROAD);
  if (!wants || given.text[0] || !sources_tried() || m.percent < 0 || m.percent >= UP_BELOW) return;
  if (!packs_road_there(&wanted)) { waited = 1; return; }
  if (!trial_begin(trial + ROAD)) { no_mark(); return; }
  given = wanted;
  tile_set_text("roadThere", given.text, (int)ihu_wcslen(given.text));
  if (!waited && !road_silent(&before, &given)) ihu_log(L"[scenery] The page has %s: " IN_USE, road_told(&given).text, m.percent, m.megabytes);
  before = given;
}

/* ---- from outside ---- */

void scenery_begin(void)
{
  if (trial_ends(trial + PICTURES) > 1) leave_out(PICTURES, L"two runs ended within the first 10 s of it on the screen");
  if (trial_ends(trial + ROAD) > 1) leave_out(ROAD, L"two runs ended within the first 10 s of it on the screen");
}

int scenery_beat(int moves)
{
  static DWORD last;
  DWORD now = GetTickCount(), passed = now - last;
  if (passed < LOOK_MS) return 0;
  last = now;
  if (passed > HELD_MS) passed = 0;                      /* the unit held the app, or this is the first look */
  Memory m = memory_now();
  int shown = tile_shown(), new_frames = frames;
  frames = 0;
  int settled = now - changed_at >= SETTLE_MS;
  if (step && settled && m.percent >= BACK_FROM) back(m);
  if (shown && step && on_screen >= PICTURES) on_the_screen(trial + PICTURES, passed, m);
  int road = shown && given.text[0] && road_same(&given, &wanted) && on_screen == ROAD;
  if (road) on_the_screen(trial + ROAD, passed, m);
  if (shown && settled) up(m);
  road_look(shown, m);
  int quiet = shown && !scenery_tries();
  if (!road || !moves) return quiet;
  counted += new_frames;
  moving_ms += passed;
  if (moving_ms < FRAMES_MS) return quiet;
  if (!waited) ihu_log(L"[scenery] %d frames a second while the road moves: " IN_USE, (counted * 1000 + (int)moving_ms / 2) / (int)moving_ms, m.percent, m.megabytes);
  counted = 0;
  moving_ms = 0;
  return quiet;
}

int scenery_tries(void) { return trial[PICTURES].marked || trial[ROAD].marked; }

void scenery_frame(void) { frames++; }

void scenery_shown(int shown)
{
  if (shown) return;
  tile_set("placeWidth", 0);                             /* the kit leaves the page its last place, and sets it again when the tile comes back */
  if (!stood(trial + ROAD)) road_back();                 /* the next look takes its mark away */
  if (step && !stood(trial + PICTURES)) { give(NOTHING); trial_end(trial + PICTURES); }
}

void scenery_want(const wchar_t *road, int length)
{
  if (!road_name(road, length, &wanted)) ihu_log(L"[scenery] The page wants a road that has no road's name");
  if (!wanted.text[0] && !stood(trial + ROAD)) road_back();
}


void scenery_stands(int much) { on_screen = much; }

void scenery_end(void)
{
  trial_end(trial + PICTURES);
  trial_end(trial + ROAD);
}
