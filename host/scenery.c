/* SPDX-License-Identifier: MIT
 * The page gets the pictures first, and once they have stood, the road: 10 s on the screen in this run. Until then a mark on the disk says that they
 * are on trial (mark.h), from before the page has them. The page says when they are there: the time that it loads them does not count. The mark goes too
 * when the page gives them back, because it is hidden, the car has stopped or the memory is short: an app that ends then did not end of them. If the page
 * gets them again in the same run, the mark still says that the run before has ended under it: only a good end clears that. Whoever finds at the start that two runs in a row have ended under a mark leaves that
 * step out for as long as this version is installed; one such end may be the car that was switched off.
 * The road is on trial from when the page gets its files, not from step 2 on: that step only lets the page ask for one.
 * Unpacking a road has a mark of its own, which goes when that is over: what a run unpacks says nothing of a road that ended the run before on the
 * screen. The road of the next drive is unpacked before the page wants it, while the car is parked or the app is hidden, so that it moves at once. On the
 * screen that waits until the pictures have stood and the weather was asked once, which may change the road. A tile that comes meanwhile gets its pictures
 * at once, and the unpacking ends after the sheet in hand: until then both marks are there.
 * A car that is switched off while a road is unpacked ends the run under that mark. Each sheet that is written puts it anew, so that two such ends in a
 * row count only when the second run has written no sheet: what is done is used again, and every run gets further. */
#include "scenery.h"
#include "core.h"
#include "log.h"
#include "mark.h"
#include "road.h"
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
static Trial unpacking = { L"unpack", L"The unpacking of a road" };       /* never on the screen, so it has a mark each time */
static int step, most = ROAD;                            /* what the page has; the highest that this run may give it */
static int backed;                                       /* the last change was a step back for want of memory */
static DWORD changed_at;                                 /* then the page got its step. The memory in use shows what a step takes or frees only some time after it */

static RoadName wanted, ahead, given, unpacked;          /* by the page, for now and for the next drive; to the page; what road.c was asked for last */
static int refused;                                      /* wanted could not be had: not tried again before the page asks again */
static int settled;                                      /* unpacked is whole on the disk, or cannot be had: not unpacked ahead again */
static int written;                                      /* road_written at the last look */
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
  ihu_log(L"[scenery] %s: 10 s on the screen, " IN_USE, t->name, m.percent, m.megabytes);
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
  if (given.text[0]) tile_set_text("roadFiles", L"", 0);
  given = none;
}

static void back(Memory m)
{
  static const RoadName none;
  if (step == ROAD) { road_back(); road_stop(&none); }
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

static int ahead_may(int shown)                          /* nothing that the page waits for comes after it. Without a place its hour is the car's word for the dark, which a garage gives by day too */
{
  if (most < ROAD || !ahead.text[0] || source_hour() == HOUR_UNKNOWN) return 0;
  return !shown || (stood(trial + PICTURES) && !source_weather_first());
}

static void road_look(int shown, Memory m)
{
  static const RoadName none;
  RoadState s = road_state();
  const RoadName *aim = shown && wanted.text[0] ? &wanted : ahead_may(shown) ? &ahead : &none;      /* what the page wants now goes before the next drive */
  if (!given.text[0]) trial_end(trial + ROAD);
  if (s == ROAD_BUSY) {
    if (!road_same(&unpacked, aim) || m.percent >= BACK_FROM) road_stop(aim);
    if (road_written() == written) return;
    written = road_written();
    trial_good(&unpacking);                              /* a run that ends from here on is no second one in a row */
    if (!trial_begin(&unpacking)) { road_stop(aim); road_back(); no_mark(); }
    return;
  }
  if (s == ROAD_READY || s == ROAD_FAILED) trial_good(&unpacking);
  else trial_end(&unpacking);
  written = road_written();
  if (s != ROAD_IDLE) settled = s != ROAD_STOPPED;
  int may = shown && step == ROAD && wanted.text[0], room = sources_tried() && m.percent >= 0 && m.percent < UP_BELOW;
  if (s == ROAD_READY && may && road_same(&unpacked, &wanted)) {
    if (!trial_begin(trial + ROAD)) { no_mark(); return; }
    wchar_t files[320];
    given = wanted;
    road_files(&given, files);
    tile_set_text("roadFiles", files, (int)ihu_wcslen(files));
    if (!road_silent()) ihu_log(L"[scenery] The page has %s: " IN_USE, road_told(&given).text, m.percent, m.megabytes);
  }
  if (s == ROAD_FAILED && road_same(&unpacked, &wanted)) refused = 1;
  if (may && !refused && !road_same(&given, &wanted) && room) {
    road_back();                                         /* its files may go now */
    trial_end(trial + ROAD);
    if (!trial_begin(&unpacking)) { no_mark(); return; }
    unpacked = wanted;
    settled = 0;
    refused = !road_unpack(&unpacked, &given);
    if (!refused && !road_silent()) ihu_log(L"[scenery] The page wants %s: " IN_USE, road_told(&unpacked).text, m.percent, m.megabytes);
    if (!refused) return;
  } else if (aim == &ahead && room && !road_same(&given, &ahead) && !(settled && road_same(&unpacked, &ahead))) {
    if (!trial_begin(&unpacking)) { no_mark(); return; }
    unpacked = ahead;
    settled = !road_unpack(&unpacked, &given);
    if (!settled && !road_silent()) ihu_log(L"[scenery] For the next drive, %s: " IN_USE, road_told(&unpacked).text, m.percent, m.megabytes);
    if (!settled) return;
  }
}

/* ---- from outside ---- */

void scenery_begin(void)
{
  if (trial_ends(trial + PICTURES) > 1) leave_out(PICTURES, L"two runs ended within the first 10 s of it on the screen");
  if (trial_ends(trial + ROAD) > 1) leave_out(ROAD, L"two runs ended within the first 10 s of it on the screen");
  if (trial_ends(&unpacking) > 1) leave_out(ROAD, L"two runs ended while it was unpacked");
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
  int quiet = shown && !trial[PICTURES].marked && !trial[ROAD].marked && !unpacking.marked;
  if (!road || !moves) return quiet;
  counted += new_frames;
  moving_ms += passed;
  if (moving_ms < FRAMES_MS) return quiet;
  ihu_log(L"[scenery] %d frames a second while the road moves: " IN_USE, (counted * 1000 + (int)moving_ms / 2) / (int)moving_ms, m.percent, m.megabytes);
  counted = 0;
  moving_ms = 0;
  return quiet;
}

int scenery_tries(void) { return trial[PICTURES].marked || trial[ROAD].marked || unpacking.marked; }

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
  refused = 0;
  if (!wanted.text[0] && !stood(trial + ROAD)) road_back();
}

void scenery_ahead(const wchar_t *road, int length)
{
  if (!road_name(road, length, &ahead)) ihu_log(L"[scenery] The page names a road for the next drive that has no road's name");
}

void scenery_stands(int much) { on_screen = much; }

void scenery_end(void)
{
  trial_end(trial + PICTURES);
  trial_end(trial + ROAD);
  trial_end(&unpacking);
}
