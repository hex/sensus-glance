/* SPDX-License-Identifier: MIT */
#include "provider.h"
#include "log.h"
#include "mark.h"
#include "packs.h"
#include "pictures.h"

/* ---- Qt 5.1.0, as far as it is needed here: qlist.h, qimage.h, qqmlengine.h ---- */

typedef struct { void *d; } String;                      /* QString */
typedef struct { int count, room, first, end; void *at[1]; } List;      /* QListData::Data, to which a QList points */
enum { RGB32 = 4, ARGB32_PREMULTIPLIED = 6 };            /* QImage::Format */
enum { IMAGE = 0, ASYNCHRONOUS = 1 };                    /* QQmlImageProviderBase::ImageType, and its Flag: Qt loads on a thread of its own, whatever the page says */

static struct {
  void *(*all_windows)(List **to);
  void *(*engine)(void *view);
  void (*add_provider)(void *engine, const String *name, void *provider);
  void *(*string)(String *to, const wchar_t *from, int length);
  const wchar_t *(*text)(const String *from);
  void *(*image)(void *to, void *points, int wide, int high, int row_bytes, int format, void (*cleanup)(void *), void *info);
} qt;

static int load(void)                                    /* 0: something is missing, and the log says what */
{
  static const struct { void **to; const wchar_t *dll, *name; } want[] = {
    { (void **)&qt.all_windows, L"Qt5Gui.dll", L"?allWindows@QGuiApplication@@SA?AV?$QList@PAVQWindow@@@@XZ" },
    { (void **)&qt.engine, L"Qt5Quick.dll", L"?engine@QQuickView@@QBAPAVQQmlEngine@@XZ" },
    { (void **)&qt.add_provider, L"Qt5Qml.dll", L"?addImageProvider@QQmlEngine@@QAAXABVQString@@PAVQQmlImageProviderBase@@@Z" },
    { (void **)&qt.string, L"Qt5Core.dll", L"?fromWCharArray@QString@@SA?AV1@PBGH@Z" },
    { (void **)&qt.text, L"Qt5Core.dll", L"?utf16@QString@@QBAPBGXZ" },
    { (void **)&qt.image, L"Qt5Gui.dll", L"??0QImage@@QAA@PAEHHHW4Format@0@P6AXPAX@Z2@Z" },
  };
  int all = 1;
  for (int i = 0; i < (int)(sizeof want / sizeof *want); i++) {
    HANDLE dll = LoadLibraryW(want[i].dll);
    *want[i].to = dll ? GetProcAddressW(dll, want[i].name) : 0;
    if (*want[i].to) continue;
    ihu_log(L"[pictures] Qt has no %s: no image provider", want[i].name);
    all = 0;
  }
  return all;
}

/* ---- one picture, on Qt's reader thread ---- */

enum { TOLD_MOST = 3 };                                  /* faults that the log gets in a run. It never gets a name: the hour in a road's name tells the position by the sun */
static int faults;                                       /* atomic */
static struct { DWORD points, bytes, decode_ms, read_ms; } took;        /* in this run: only the reader thread has them */

/* A clear point, whose own size is 1 by 1 too: the page goes by that (Picture.qml). Never a null picture: Qt would write its address into the log, and with it the name */
static void *no_picture(void *to, Size *size, const wchar_t *line, int error)
{
  static unsigned clear;                                 /* the one point; nobody writes it */
  *size = (Size){ 1, 1 };
  if (__atomic_add_fetch(&faults, 1, __ATOMIC_RELAXED) <= TOLD_MOST) ihu_log(line, error);
  qt.image(to, &clear, 1, 1, sizeof clear, ARGB32_PREMULTIPLIED, 0, 0);
  return to;
}

/* As readImage in Qt's qquickpixmapcache.cpp does it for a file: only ever smaller, by the smaller of the two ratios */
static Size fitted(Size own, Size most)
{
  double ratio = 1;
  if (most.wide > 0 && most.wide < own.wide) ratio = (double)most.wide / own.wide;
  if (most.high > 0 && most.high < own.high && (double)most.high / own.high < ratio) ratio = (double)most.high / own.high;
  Size s = { (int)(own.wide * ratio + 0.5), (int)(own.high * ratio + 0.5) };      /* qRound */
  return (Size){ s.wide ? s.wide : 1, s.high ? s.high : 1 };
}

static void tell_times(void)                             /* nobody knows yet how fast a unit is: once after some still pictures, once after a road too */
{
  static const DWORD after[] = { 3000000, 18000000 };    /* points */
  static int told;
  if (told == sizeof after / sizeof *after || took.points < after[told]) return;
  told++;
  ihu_log(L"[pictures] Decoding takes %d ms for a million points, reading %d ms for a megabyte", took.decode_ms * 1000 / (took.points / 1000), took.read_ms * 1000 / (took.bytes / 1000 + 1));
}

/* ---- the six virtual functions of QQuickImageProvider, in the order of its header and that of its base ----
 * MSVC passes this, then the place of a result that is a class, then the arguments, and its callers may read that place back from r0. clang does not put
 * it there when a function returns a class. So the place is an argument like the others here, and what is returned. */

typedef struct { void *const *table; } Provider;

static void *destroy(Provider *self, unsigned how) { (void)how; return self; }   /* it is no memory of the heap */
static int image_type(Provider *self) { (void)self; return IMAGE; }
static int *flags(Provider *self, int *to) { (void)self; *to = ASYNCHRONOUS; return to; }

static void *request_image(Provider *self, void *to, const String *id, Size *size, const Size *requested)
{
  (void)self;
  Decoded d;
  const PictureEntry *p = picture_find(qt.text(id));
  if (!p) return no_picture(to, size, L"[pictures] A picture is not in the list", 0);
  DWORD began = GetTickCount();
  BYTE *file = picture_bytes(p);
  if (!file) {
    DWORD unread = GetLastError();
    packs_doubt(p->pack);
    return no_picture(to, size, L"[pictures] A picture cannot be read: error %d", unread);
  }
  DWORD there = GetTickCount();
  Size s = fitted(p->size, *requested);
  int error = webp_read(file, p->bytes, s, &d);
  ihu_free(file);
  if (error) {
    packs_doubt(p->pack);
    return no_picture(to, size, L"[pictures] A picture cannot be decoded: error %d", error);
  }
  *size = p->size;
  took.points += p->size.wide * p->size.high;
  took.bytes += p->bytes;
  took.read_ms += there - began;
  took.decode_ms += GetTickCount() - there;
  tell_times();
  qt.image(to, d.points, s.wide, s.high, s.wide * 4, d.clear ? ARGB32_PREMULTIPLIED : RGB32, ihu_free, d.points);
  return to;
}

static void never(void) { __builtin_trap(); }            /* requestPixmap and requestTexture: Qt asks for what image_type says */

static void *const table[6] = { destroy, image_type, flags, request_image, never, never };
static Provider provider = { table };

/* ---- from outside ---- */

static int there;

/* The kit gives an app no way to its view, but Qt knows the windows, and the view is the only one. The list and the name stay as they are: some bytes, once */
void provider_begin(void)
{
  static const wchar_t mark[] = L"provider";
  List *windows;
  String name;
  if (mark_ends(mark)) { ihu_log(L"[pictures] No image provider: the app ended while Qt was given it"); return; }
  if (!load()) return;
  if (!mark_put(mark, 0)) { ihu_log(L"[pictures] No image provider: the disk takes no mark"); return; }
  qt.all_windows(&windows);
  if (windows->end - windows->first == 1) {
    qt.string(&name, L"glance", 6);
    qt.add_provider(qt.engine(windows->at[windows->first]), &name, &provider);
    there = 1;
  } else ihu_log(L"[pictures] No image provider: Qt has %d windows, not one", windows->end - windows->first);
  mark_drop(mark);
}

int provider_there(void) { return there; }
int provider_faults(void) { return __atomic_load_n(&faults, __ATOMIC_RELAXED); }
