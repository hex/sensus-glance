/* SPDX-License-Identifier: MIT
 * Car Data's side of the program: the moments that the kit's tile.cpp calls (kit/host/tile.h), and what the page is told. */
#include "decode.h"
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

/* ---- the page. A number it cannot know is NONE there ---- */

enum { NONE = -1 };
enum { PARTS_NONE, PARTS_NEED_SHUT, PARTS_KNOWN };       /* main.qml's partsState */

static void tell(const char *name, const wchar_t *text) { tile_set_text(name, text, (int)ihu_wcslen(text)); }

static void show(void)
{
  static const char *const SAYS[SOURCES] = { [LIVE] = "liveSays", [MORE] = "moreSays", [SETTINGS] = "settingsSays" };
  static const char *const TYRE[TYRES] = { "tyre1", "tyre2", "tyre3", "tyre4" }, *const TYRE_RAW[TYRES] = { "tyreRaw1", "tyreRaw2", "tyreRaw3", "tyreRaw4" };
  const Blocks from = { source_block(LIVE), source_block(MORE), source_block(SETTINGS) /* its tyres come first */, shut_known ? shut : 0 };
  Snapshot car;
  wchar_t says[SAYS_TEXT], raw[RAW_TEXT];
  int open = 0;
  decode(&from, &car);
  for (int i = 0; i < TYRES; i++) {
    tile_set(TYRE[i], car.tyre[i].known ? car.tyre[i].millibar : NONE);
    tile_set(TYRE_RAW[i], from.tyres ? from.tyres[i] : NONE);
  }
  tile_set("range", car.range.known ? car.range.amount : NONE);
  for (int i = 0; i < PARTS; i++) open |= (car.part[i] == PART_OPEN) << i;
  tile_set("partsState", !from.more ? PARTS_NONE : !from.shut ? PARTS_NEED_SHUT : PARTS_KNOWN);
  tile_set("partsOpen", open);
  for (int i = 0; i < SOURCES; i++) { source_says(i, says); tell(SAYS[i], says); }
  source_raw(LIVE, raw); tell("liveRaw", raw);
  source_raw(MORE, raw); tell("moreRaw", raw);
}

/* ---- the moments ---- */

void on_start(void) { shut_load(); sources_begin(); show(); }
void on_beat(void) { if (sources_beat()) show(); }
