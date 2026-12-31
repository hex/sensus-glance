/* SPDX-License-Identifier: MIT
 * Glance's side of the program: the moments that the kit's tile.cpp calls (kit/host/tile.h), and what the page is told. */
#include "clock.h"
#include "decode.h"
#include "keep.h"
#include "life.h"
#include "log.h"
#include "packs.h"
#include "provider.h"
#include "scenery.h"
#include "sky.h"
#include "sources.h"
#include "tile.h"
#include "touch.h"

/* ---- how the parts look when all is shut: nobody has written down what their numbers mean, so the owner says when. data\shut has them ---- */

static BYTE shut[PARTS];
static int shut_known;

static void shut_load(void)
{
  int bytes = keep_read(L"shut", shut, PARTS);
  shut_known = bytes == PARTS;
  if (bytes >= 0 && !shut_known) ihu_log(L"[shut] data\\shut has not %d bytes: left out", PARTS);
}

static int shut_save(const BYTE *more)                   /* 0: it could not be kept */
{
  if (!keep_write(L"shut", more, PARTS)) return 0;
  memcpy(shut, more, PARTS);
  return shut_known = 1;
}

/* ---- the look, by the user's choice: the car's own drive mode is not known. data\look has its word, filled up with zeros ---- */

enum { LOOK_BYTES = 8 };
static const char LOOK[][LOOK_BYTES] = { "comfort", "eco", "dynamic", "offroad" };

static const char *look_of(const char word[LOOK_BYTES])  /* what is none of them is the first */
{
  for (int i = 1; i < (int)(sizeof LOOK / sizeof *LOOK); i++) if (!memcmp(word, LOOK[i], LOOK_BYTES)) return LOOK[i];
  return LOOK[0];
}

static const char *look_load(void)
{
  char word[LOOK_BYTES] = { 0 };
  return look_of(keep_read(L"look", word, LOOK_BYTES) <= LOOK_BYTES ? word : LOOK[0]);
}

/* ---- the page. A number it cannot know is NONE there ---- */

enum { NONE = -1 };
enum { NO_DEGREES = -100, NO_MOON = -1000 };             /* outside, and the four of the moon, when they are not known */
enum { PARTS_NONE, PARTS_NEED_SHUT, PARTS_KNOWN };       /* main.qml's partsState */

static void tell(const char *name, const wchar_t *text) { tile_set_text(name, text, (int)ihu_wcslen(text)); }

static void show_look(const char *look)
{
  wchar_t word[LOOK_BYTES];
  for (int i = 0; i < LOOK_BYTES; i++) word[i] = (BYTE)look[i];
  tell("mode", word);
}

/* The hour is by the sun: by the weather's times, else worked out for the place; without a place as the car has it */
static void show_sky(Hour by_car)
{
  static const wchar_t *const HOUR[] = { [HOUR_UNKNOWN] = L"", [HOUR_DAY] = L"day", [HOUR_NIGHT] = L"night", [HOUR_DUSK] = L"dusk" };
  static const wchar_t *const SKY[] = { [SKY_CLEAR] = L"clear", [SKY_RAIN] = L"rain", [SKY_SNOW] = L"snow" };
  unsigned now;
  const Weather *w = source_weather(&now);
  Hour by_sun = w ? sky_hour(w, now) : source_hour();
  tell("hour", HOUR[by_sun ? by_sun : by_car]);
  tell("weather", w ? SKY[w->sky] : L"");
  tile_set("outside", w ? w->temperature : NO_DEGREES);
  Moon moon;
  if (!source_moon(&moon)) moon = (Moon){ NO_MOON, NO_MOON, NO_MOON, NO_MOON };
  tile_set("moonHeight", moon.height);
  tile_set("moonDirection", moon.direction);
  tile_set("moonPhase", moon.phase);
  tile_set("moonTilt", moon.tilt);
}

static void show(void)
{
  static const char *const SAYS[SOURCES] = { [LIVE] = "liveSays", [MORE] = "moreSays", [SETTINGS] = "settingsSays", [POSITION] = "positionSays", [MOTION] = "motionSays", [WEATHER] = "weatherSays", [PACKS] = "packsSays", [PROFILE] = "profileSays" };
  static const char *const TYRE[TYRES] = { "tyre1", "tyre2", "tyre3", "tyre4" }, *const TYRE_RAW[TYRES] = { "tyreRaw1", "tyreRaw2", "tyreRaw3", "tyreRaw4" };
  const Blocks from = { source_block(LIVE), source_block(MORE), source_block(SETTINGS), shut_known ? shut : 0 };
  Snapshot car;
  wchar_t says[SAYS_TEXT], raw[RAW_TEXT];
  int open = 0;
  decode(&from, &car);
  for (int i = 0; i < TYRES; i++) {
    tile_set(TYRE[i], car.tyre[i].known ? car.tyre[i].millibar : NONE);
    tile_set(TYRE_RAW[i], from.settings ? from.settings[i] : NONE);
  }
  tile_set("range", car.range.known ? car.range.amount : NONE);
  tile_set("fuelNow", car.fuel_now.known ? car.fuel_now.tenths : NONE);
  tile_set("fuelAverage", car.fuel_average.known ? car.fuel_average.tenths : NONE);
  show_sky(car.hour);
  tile_set("lamps", car.hour == HOUR_NIGHT ? 1 : NONE);  /* with the light switch on AUTO the dark lights them, in a garage by day too. Else the page goes by the sun */
  for (int i = 0; i < PARTS; i++) open |= (car.part[i] == PART_OPEN) << i;
  tile_set("partsState", !parts_given(from.more) ? PARTS_NONE : !from.shut ? PARTS_NEED_SHUT : PARTS_KNOWN);
  tile_set("partsOpen", open);
  for (int i = 0; i < SOURCES; i++) { source_says(i, says); tell(SAYS[i], says); }
  static const char *const profile_names[PROFILE_FIELDS] = {
    "vehicleType", "engineCode", "propulsionCode", "gearboxCode", "unitCode", "audioCode",
    "steeringCode", "instrumentCode", "hudCode", "telematicsCode", "modelYear"
  };
  for (int i = 0; i < PROFILE_FIELDS; i++)
    tile_set(profile_names[i], source_profile(i));
  source_raw(LIVE, raw); tell("liveRaw", raw);
  source_raw(MORE, raw); tell("moreRaw", raw);
}

static void show_way(void)
{
  static int speed = NONE, heading = NONE;               /* as the page has them */
  Speed s = source_speed();
  Heading h = source_heading();
  int kmh = s.known ? s.kmh : NONE, degrees = h.known ? h.degrees : NONE;
  if (kmh != speed) tile_set("speed", speed = kmh);
  if (degrees != heading) tile_set("heading", heading = degrees);
}

static void show_faults(void)
{
  static int told;
  int now = provider_faults();
  if (now != told) tile_set("pictureFaults", told = now);
}

static void show_packs(void)
{
  static int told = NONE;
  int now = packs_have();
  if (now == told) return;
  tile_set("stillsAll", packs_stills_all());
  tile_set("stillsHave", packs_stills_have());
  tile_set("picturesAll", packs_all());
  tile_set("picturesHave", told = now);
}

/* ---- what the page asks for ---- */

void keep_mark(const wchar_t *what, int length)
{
  static int marks;
  wchar_t live[RAW_TEXT], more[RAW_TEXT], settings[RAW_TEXT], said[SAYS_TEXT];
  (void)length;
  sources_ask_now();
  Clock c = clock_now();
  source_raw(LIVE, live);
  source_raw(MORE, more);
  source_raw(SETTINGS, settings);
  wsprintfW(said, L"%02d:%02d:%02d UTC", c.hour, c.minute, c.second);
  ihu_log(L"[mark] %d %s at %s: live %s; more %s; settings %s", ++marks, what, said, live, more, settings);
  log_news();                                            /* to the stick at once: it may be pulled next */
  wsprintfW(said, L"Mark %d: %s, %02d:%02d:%02d UTC", marks, what, c.hour, c.minute, c.second);
  tell("markSays", said);
  show();
}

void keep_shut(void)
{
  wchar_t said[SAYS_TEXT];
  sources_ask_now();
  Clock c = clock_now();
  const BYTE *more = source_block(MORE);
  if (!parts_given(more)) wsprintfW(said, L"Not kept: the car does not give the doors");
  else if (!shut_save(more)) wsprintfW(said, L"Not kept: the disk takes no file, error %u", GetLastError());
  else wsprintfW(said, L"Kept at %02d:%02d:%02d UTC", c.hour, c.minute, c.second);
  ihu_log(L"[shut] %s", said);
  tell("shutSays", said);
  show();
}

void want_look(const wchar_t *mode, int length)
{
  char word[LOOK_BYTES] = { 0 };
  for (int i = 0; i < length && i < LOOK_BYTES; i++) word[i] = mode[i] < 128 ? (char)mode[i] : '?';
  const char *look = look_of(word);
  if (!keep_write(L"look", look, LOOK_BYTES)) ihu_log(L"[look] %s is not kept: error %u", mode, GetLastError());
  show_look(look);
}

/* The roads whose packs come first. scenery.c says when the page gets one */
static RoadName road_now, road_next;

void want_road(const wchar_t *road, int length)
{
  road_name(road, length, &road_now);
  scenery_want(road, length);
}

void want_road_next(const wchar_t *road, int length)
{
  if (!road_name(road, length, &road_next)) ihu_log(L"[packs] The page names a road for the next drive that has no road's name");
}

/* The index in main.qml's paint palette. Zero uses the original artwork. */
enum { PAINT_COUNT = 4 };

static int paint_load(void)
{
  BYTE paint;
  return keep_read(L"paint", &paint, 1) == 1 && paint < PAINT_COUNT ? paint : 0;
}

void want_paint(int index)
{
  if (index < 0 || index >= PAINT_COUNT) return;
  BYTE paint = (BYTE)index;
  int saved = keep_write(L"paint", &paint, 1);
  if (!saved) ihu_log(L"[paint] %d is not kept: error %u", index, GetLastError());
  tile_set("paintSaved", saved);
  tile_set("paintIndex", index);
}

/* Stable indices into the manual choices in Profile.qml. Zero means unspecified. */
enum { MODELS = 10, TRIMS = 10 };

void want_profile(int model, int trim)
{
  if (model < 0 || model >= MODELS || trim < 0 || trim >= TRIMS) return;
  BYTE choice[2] = { model, trim };
  int saved = keep_write(L"profile", choice, sizeof choice);
  if (!saved) ihu_log(L"[profile] The choice is not kept: error %u", GetLastError());
  tile_set("profileSaved", saved);
  tile_set("modelIndex", model);
  tile_set("trimIndex", trim);
}

static void profile_load(void)
{
  BYTE choice[2];
  if (keep_read(L"profile", choice, sizeof choice) != sizeof choice || choice[0] >= MODELS || choice[1] >= TRIMS) return;
  tile_set("modelIndex", choice[0]);
  tile_set("trimIndex", choice[1]);
}

/* ---- the moments ---- */

void on_start(void)
{
  wchar_t before[BEFORE_TEXT];
  life_begin(before);
  tell("beforeSays", before);
  shut_load();
  show_look(look_load());
  tile_set("paintIndex", paint_load());
  profile_load();
  road_leftovers();
  packs_begin();
  provider_begin();
  tile_set("picturesTaken", provider_there());
  sources_begin();
  scenery_begin();
  show();
}

void on_beat(void)
{
  life_beat();
  static DWORD shown_at;
  if (sources_beat() || GetTickCount() - shown_at >= 60000 /* the sun moves, and the weather grows old */) { show(); shown_at = GetTickCount(); }
  show_way();
  show_faults();
  show_packs();
  Speed s = source_speed();
  if (scenery_beat(s.known && s.kmh) && source_ask_weather()) show();
  if (provider_there() && source_ask_packs(&road_now, &road_next, scenery_tries())) show();       /* else nobody could show them */
}

/* Where the page leaves the screen or the app ends, sources_hidden comes before all else: what follows it writes to the disk, which can take seconds, and a request for the
 * weather that is under way would go out meanwhile. The unit says the place first and hides the window after it, so on_placed is the earliest word of a page that goes */
void on_shown(int shown) { if (!shown) sources_hidden(); scenery_shown(shown); }
void on_frame(void) { scenery_frame(); }
void on_event(int type) { touch_event(type); }
void on_placed(const TilePlace *place) { if (place->state != TILE_HALF && place->state != TILE_FULL) sources_hidden(); life_state(place->state); }
void on_end(void) { sources_hidden(); life_end(); scenery_end(); sources_end(); }
