# SPDX-License-Identifier: GPL-3.0-only
"""Qt's side of an image provider, for CarSim: QQmlEngine takes it, and a reader thread asks it for pictures, as Qt 5.1.0 does
(qquickpixmapcache.cpp, qquickimageprovider.h, qimage.cpp, qlist.h). own.picture says which pictures, own.qt_lacks what the DLLs do not export.

How MSVC calls a virtual function on ARM: r0 this, r1 the place of a result that is a class, then the arguments; the fifth word is on the stack.
The function returns that place in r0. A result is read here from its place, never from r0.

Failure cases:
- A name that no DLL has, or that is asked of another DLL than its own.
- The engine asked of what is no view: the list of windows has free places before its first window.
- An order of the virtual functions, or registers, that are not Qt's. The size and the wanted size changed places.
- A wrong name or type of the provider; a picture loaded on Qt's own thread, because the flag is not there.
- A null picture: Qt writes its address into the log, and with it the hour of a road.
- Red for blue, colours not multiplied by the alpha, a format that Qt reads otherwise, rows with a gap.
- A size that Qt would not give a picture out of a file.
- Points freed while Qt has them, twice or never, or points of the heap without a function that frees them.
- A pack that is missing, short or damaged ends the app, or the page does not hear of it, or the log names it.
- The app ends while Qt takes the provider, at every start again.
"""
import struct

QT = {'?allWindows@QGuiApplication@@SA?AV?$QList@PAVQWindow@@@@XZ': 'qt5gui.dll',
      '??0QImage@@QAA@PAEHHHW4Format@0@P6AXPAX@Z2@Z': 'qt5gui.dll',
      '?engine@QQuickView@@QBAPAVQQmlEngine@@XZ': 'qt5quick.dll',
      '?addImageProvider@QQmlEngine@@QAAXABVQString@@PAVQQmlImageProviderBase@@@Z': 'qt5qml.dll',
      '?fromWCharArray@QString@@SA?AV1@PBGH@Z': 'qt5core.dll',
      '?utf16@QString@@QBAPBGXZ': 'qt5core.dll'}
ANY_THREAD = {'??0QImage@@QAA@PAEHHHW4Format@0@P6AXPAX@Z2@Z': '0QImage', '?utf16@QString@@QBAPBGXZ': 'utf16@QString'}      # the simulator refuses a Qt function on a second thread by its '?'
ENGINE = 0x7008
IMAGE_TYPE, FLAGS, REQUEST_IMAGE, SLOTS = 1, 2, 3, 6                # 0 is the destructor, 4 and 5 are for a pixmap and a texture
IMAGE, ASYNCHRONOUS, RGB32, PREMULTIPLIED = 0, 1, 4, 6              # ImageType, Flag, Format
NOBODY_WROTE = 0xCCCCCCCC
# ARM: calls one function after the other. Its stub gets what the last one left in r0, and gives the place of six words: r0 to r3, the one on the stack, the function
READER = 0xE92D4010, 0xE24DD008, 0xE59FC024, 0xE12FFF3C, 0xE3500000, 0x028DD008, 0x08BD8010, 0xE590C010, 0xE58DC000, 0xE590C014, 0xE890000F, 0xE12FFF3C, 0xEAFFFFF4


class ProviderSim:
    provider, flags_at, reader_calls = 0, 0, None

    def GetProcAddressW(self, mod, name, *_):
        dll, symbol = self.mods.get(mod, ''), self.wstr(name)
        if symbol not in QT: return super().GetProcAddressW(mod, name, *_)
        if QT[symbol] != dll: self.problem(f'{symbol} is asked of {dll!r}')
        if symbol in self.own.qt_lacks: return self.no(127)
        return self.stub(dll, ANY_THREAD.get(symbol, symbol))

    # ---- the way to the engine ----
    def q_allWindows_QGuiApplication(self, ret, *_):
        """QListData::Data: a count, the room, the first and the end, then the places"""
        data = self.alloc(16 + 4 * 4)
        self.wr(data, struct.pack('<8I', 1, 4, 2, 3, NOBODY_WROTE, NOBODY_WROTE, self.view, NOBODY_WROTE))
        self.w32(ret, data)
        return ret

    def q_engine_QQuickView(self, this, *_):
        if this != self.view: self.problem(f'the engine is asked of {this:#x}, which is not the view')
        return ENGINE

    def q_addImageProvider_QQmlEngine(self, this, name, provider, *_):
        if this != ENGINE or self.string(name) != 'glance': self.problem(f'a provider {self.string(name)!r} for {this:#x}')
        self.ends('provider')
        table = self.r32(provider)
        if not all(self.r32(table + 4 * i) & 1 for i in range(SLOTS)): self.problem('the provider has not six functions')
        self.provider = provider
        self.wanted_pictures, self.asked, self.jobs, self.with_qt, self.returning = list(enumerate(self.own.picture)), None, [], {}, 0
        print('sim: Qt has the image provider', flush=True)

    def slot(self, i): return self.r32(self.r32(self.provider) + 4 * i)

    # ---- Qt's own thread: QQuickPixmap::load asks for the flags, and the picture that has been on the screen goes ----
    def qt_next(self, r0=0, *a):
        if self.flags_at:
            if r0 != self.flags_at: self.problem(f'flags() returns {r0:#x}, not the place of its result')
            if self.r32(self.flags_at) != ASYNCHRONOUS: self.problem(f'the flags are {self.r32(self.flags_at):#x}: Qt loads the picture on its own thread')
            self.flags_at = 0
            self.jobs.append(self.asked)
        if self.provider and self.wanted_pictures and self.now() >= self.wanted_pictures[0][1][0]:
            self.asked = self.wanted_pictures.pop(0)
            self.flags_at = self.alloc(4)
            self.w32(self.flags_at, NOBODY_WROTE)
            if not self.reader_calls: self.start_reader()
            self.wr(self.args, struct.pack('<4I', self.provider, self.flags_at, 0, 0))
            return self.slot(FLAGS)
        return super().qt_next(r0, *a)

    # ---- Qt's reader thread: QQuickPixmapReader::processJob ----
    def start_reader(self):
        self.reader_calls = self.reads()
        next(self.reader_calls)
        code = self.alloc(4 * len(READER) + 4)
        self.wr(code, struct.pack(f'<{len(READER) + 1}I', *READER, self.stub('sim', 'reader_next')))
        self.reader_words = self.alloc(24)
        self.CreateThread(0, 0, code, 0, 0, 0)

    def find(self, dll, name): return self.reader_next if name == 'reader_next' else super().find(dll, name)

    def reader_next(self, r0, *_):
        self.wr(self.reader_words, struct.pack('<6I', *self.reader_calls.send(r0)))
        return self.reader_words

    def reads(self):
        """each yield is a call: r0 to r3, the word on the stack, the function. It gives what the function left in r0"""
        yield
        while True:
            while not self.jobs: self.rest(0.005)
            n, (_, name, wide, high) = self.jobs.pop(0)
            kind = yield self.provider, 0, 0, 0, 0, self.slot(IMAGE_TYPE)
            if kind != IMAGE: self.problem(f'the type of the provider is {kind}')
            image, name_at, size, wanted = (self.alloc(k) for k in (16, 4, 8, 8))
            self.wr(image, struct.pack('<4I', *[NOBODY_WROTE] * 4))
            self.new_string(name_at, name)
            self.wr(size, struct.pack('<2i', -1, -1))
            self.wr(wanted, struct.pack('<2i', wide, high))
            self.made = None
            r0 = yield self.provider, image, name_at, size, wanted, self.slot(REQUEST_IMAGE)
            if r0 != image: self.problem(f'requestImage() returns {r0:#x}, not the place of its result')
            self.take_picture(n, image, struct.unpack('<2i', self.rd(size, 8)))

    def q_0QImage(self, this, points, wide, high, row, form, cleanup, info, *_):
        """QImage(uchar *, int, int, int, Format, QImageCleanupFunction, void *). As QImageData::create, it makes a null picture of what does not fit"""
        self.made = this, points, wide, high, row, form, cleanup, info
        good = points and 0 < wide < 1 << 15 and 0 < high < 1 << 15 and row >= 4 * wide and form in (RGB32, PREMULTIPLIED)
        self.wr(this, struct.pack('<4I', 0x7009, 0, 0, points if good else 0))      # QPaintDevice's table, painters and reserved, then the data
        return this

    def take_picture(self, n, image, size):
        """what Qt has on the screen is a file for the test: the points in their format, without a gap between the rows"""
        if not self.made or self.made[0] != image or not self.r32(image + 12):
            self.problem(f'picture {n} is null: Qt writes its address into the log')
            return
        _, points, wide, high, row, form, cleanup, info = self.made
        (self.root.parent / f'picture-{n}').write_bytes(b''.join(self.rd(points + row * y, 4 * wide) for y in range(high)))
        print(f'sim: picture {n} has {wide} x {high} of {size[0]} x {size[1]}, format {form}', flush=True)
        if points in self.blocks and not cleanup: self.problem(f'nobody frees picture {n}')
        if not cleanup: return
        self.with_qt[points] = n
        self.todo += [lambda: setattr(self, 'returning', points), (cleanup, info, 0, 0, 0), lambda: self.returned(points)]

    def returned(self, points):
        self.returning = 0
        if points in self.with_qt: self.problem(f'picture {self.with_qt.pop(points)} is not freed')

    def LocalFree(self, p, *_):
        if self.provider and p in self.with_qt:
            if p != self.returning: self.problem(f'picture {self.with_qt[p]} is freed while Qt has it')
            del self.with_qt[p]
        return super().LocalFree(p, *_)
