/* SPDX-License-Identifier: MIT
 * Car Data's side of the program: the moments that the kit's tile.cpp calls (kit/host/tile.h), and what the page is told. */
#include "clock.h"
#include "decode.h"
#include "life.h"
#include "log.h"
#include "sources.h"
#include "tile.h"

/* ---- how the parts look when all is shut: nobody has written down what their numbers mean, so the owner says when. data\shut has them ---- */

static BYTE shut[PARTS];
static int shut_known;
static void shut_path(wchar_t to[320]) { wsprintfW(to, L"%sdata\\shut", tile_base()); }

static void shut_load(void)
{
  wchar_t path[320];
  DWORD got = 0;
  shut_path(path);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return;
  shut_known = GetFileSize(f, 0) == PARTS && ReadFile(f, shut, PARTS, &got, 0) && got == PARTS;
  if (!shut_known) ihu_log(L"[shut] data\\shut has not %d bytes: left out", PARTS);
  CloseHandle(f);
}

static int shut_save(const BYTE *more)                   /* 0: it could not be kept */
{
  wchar_t path[320];
  DWORD put = 0;
  shut_path(path);
  HANDLE f = CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 0, 0, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);      /* in place: over a baseline that is there it needs no room on a full disk */
  if (f != INVALID_HANDLE_VALUE && GetFileSize(f, 0) > PARTS) {      /* not this app's file. Emptied first: shut_load takes PARTS bytes and no more */
    CloseHandle(f);
    f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  }
  if (f == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(f, more, PARTS, &put, 0) && put == PARTS;
  FlushFileBuffers(f);
  CloseHandle(f);
  if (ok) { memcpy(shut, more, PARTS); shut_known = 1; }
  return ok;
}

/* ---- the page. A number it cannot know is NONE there ---- */

enum { NONE = -1 };
enum { PARTS_NONE, PARTS_NEED_SHUT, PARTS_KNOWN };       /* main.qml's partsState */

static void tell(const char *name, const wchar_t *text) { tile_set_text(name, text, (int)ihu_wcslen(text)); }

static void show(void)
{
  static const char *const SAYS[SOURCES] = { [LIVE] = "liveSays", [MORE] = "moreSays", [SETTINGS] = "settingsSays", [POSITION] = "positionSays", [GATEWAY] = "gatewaySays" };
  static const char *const TYRE[TYRES] = { "tyre1", "tyre2", "tyre3", "tyre4" }, *const TYRE_RAW[TYRES] = { "tyreRaw1", "tyreRaw2", "tyreRaw3", "tyreRaw4" };
  static const wchar_t *const HOUR[] = { [HOUR_UNKNOWN] = L"", [HOUR_DAY] = L"day", [HOUR_NIGHT] = L"night" };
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
  tell("hour", HOUR[car.hour]);
  for (int i = 0; i < PARTS; i++) open |= (car.part[i] == PART_OPEN) << i;
  tile_set("partsState", !parts_given(from.more) ? PARTS_NONE : !from.shut ? PARTS_NEED_SHUT : PARTS_KNOWN);
  tile_set("partsOpen", open);
  for (int i = 0; i < SOURCES; i++) { source_says(i, says); tell(SAYS[i], says); }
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

void ask_engine(void)
{
  source_ask_gateway();
  show();
}

/* ---- the moments ---- */

void on_start(void)
{
  wchar_t before[BEFORE_TEXT];
  life_begin(before);
  tell("beforeSays", before);
  shut_load();
  sources_begin();
  show();
}

void on_beat(void)
{
  life_beat();
  if (sources_beat()) show();
  show_way();
}

void on_placed(const TilePlace *place) { life_state(place->state); }
void on_end(void) { life_end(); sources_end(); }
