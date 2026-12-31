#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["unicorn>=2.1", "glfw>=2.7"]
# ///
# SPDX-License-Identifier: GPL-3.0-only
"""car_sim - the kit's tile simulator with a car in it: QtVictoriaIF.dll's car signals, position and speed, AppSettingLib.dll's tyres and fuel,
Open-Meteo and the server of the pictures that ws2.dll reaches (weather_sim.py), the unit's leave to reach it (permit_sim.py), its firewall (firewall_sim.py), and Qt's side of an image provider (provider_sim.py).

It takes every option of kit/sim/ihu-tile-sim.py, and those below. Without any of them the car stands, shut, gives no position, and its unit has no function for the speed.
The stand-ins follow what was read in one IHU 3.0, and for the speed in the code of an IHU 3.2. They are no proof of what a car does."""
import argparse
import importlib.util
import math
import os
import random
import struct
import sys
import time
from pathlib import Path

import firewall_sim
import permit_sim
import provider_sim
import weather_sim

KIT = Path(os.environ.get('KIT') or Path(__file__).resolve().parents[1] / 'kit')
spec = importlib.util.spec_from_file_location('ihu_tile_sim', KIT / 'sim/ihu-tile-sim.py')
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

TURN = 200_000                                                # instructions of a second thread, some ms
cpu = T.S.Uc


def cpu_with_counted_turns(*a):
    """The kit ends the turn of a second thread after a time, and Unicorn 2.1.4 does that from a thread of its own: now and then the program then goes on in the middle of an instruction and crashes,
    as it never would on a unit. After a number of instructions Unicorn stops by itself, between two of them"""
    u = cpu(*a)
    start = u.emu_start
    u.emu_start = lambda begin, until, timeout=0, count=0: start(begin, until, count=TURN if timeout else count)
    return u


T.S.Uc = cpu_with_counted_turns

SIGNALS, STAT, USER_SETTING = 0x7011, 0x7012, 'APS_UserDataSetting'
LIVE = struct.pack('<ib4B3x7i', 1, 15, 1, 1, 1, 1, 0, 0, 0, 97, 33, 506, 750)
MORE = bytes([2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0])
SETTINGS = struct.pack('<4B2i', 104, 105, 103, 106, 90, 97)
RAW = ('live', 'more', 'settings')


class CarSim(provider_sim.ProviderSim, firewall_sim.FirewallSim, permit_sim.PermitSim, weather_sim.WeatherSim, T.TileSim):
    own = None                                                # the options below

    def __init__(self, o):
        self.called, self.ready, self.objects = set(), False, set()
        super().__init__(o)

    # ---- what a test can see: the car's functions that are called, and every property of the page ----
    def on_stub(self, uc, addr, size, _):
        dll, name = self.stubs[(addr - T.S.STUBS) // 4]
        if dll in (T.FRAMEWORK, T.SETTINGS) and name not in self.called:
            self.called.add(name)
            print(f'sim: the car is asked: {name}', flush=True)
        super().on_stub(uc, addr, size, _)

    def q_setProperty_QObject(self, o, name, v, *_):
        if v not in self.texts: print(f'sim: main.qml gets {self.cstr(name).decode()} {struct.unpack("<i", self.rd(v, 4))[0]}', flush=True)
        done = super().q_setProperty_QObject(o, name, v)
        self.stage(self.cstr(name).decode(), v)
        return done

    # ---- main.qml's stage: what the page was given stands on the screen --loads seconds later, and what it loses goes at once ----
    has, much = {'scenery': 0, 'placeWidth': 0, 'roadThere': 0}, 0
    def stage(self, name, v):
        if name not in self.has: return
        self.has = {**self.has, name: len(self.texts[v]) if v in self.texts else struct.unpack('<i', self.rd(v, 4))[0]}
        much = 0 if not (self.has['scenery'] and self.has['placeWidth']) else 2 if self.has['scenery'] > 1 and self.has['roadThere'] else 1
        if much == self.much: return
        at, self.much = self.now() + self.own.loads * (much > self.much), much
        self.signals = sorted([s for s in self.signals if s[1] != 'stands'] + [(at, 'stands', str(much))], key=lambda s: s[0])

    def CreateFileW(self, name, access, *a):
        """--gone: that file in data\\pictures is there at the start, and is no more when it is first opened"""
        mark, p = self.wstr(name).rsplit('\\', 1)[-1], self.path(name)
        if mark == self.own.gone and 'HDD3' in str(p) and p.is_file(): p.unlink(); self.own.gone = None
        if mark.startswith('asking-') and access & 0x40000000: print(f'sim: a mark is put: {mark}', flush=True)
        if mark.endswith('.part') and access & 0x40000000: print(f'sim: a pack is written: {mark[:-5]}', flush=True)
        return super().CreateFileW(name, access, *a)

    def DeleteFileW(self, name, *a):
        if '\\asking-' in self.wstr(name) and self.now() < self.own.marks_stay: return self.no(5)
        return super().DeleteFileW(name, *a)

    def GetDiskFreeSpaceExW(self, *a):
        print('sim: the disk is asked how much of it is free', flush=True)
        return self.no(120) if self.own.free_unknown else super().GetDiskFreeSpaceExW(*a)      # ERROR_CALL_NOT_IMPLEMENTED

    def FindFirstFileW(self, pattern, *a):
        if self.wstr(pattern) == '\\UH*' and self.now() < self.own.stick_at: self.last_error = 18; return T.S.INVALID      # ERROR_NO_MORE_FILES
        return super().FindFirstFileW(pattern, *a)

    folder_failed = False
    def CreateDirectoryW(self, name, *a):
        """--folder-fails: the disk is full when that folder is first made, and has room at the next try"""
        if self.own.folder_fails and not self.folder_failed and self.wstr(name).endswith('\\' + self.own.folder_fails):
            self.folder_failed = True
            return self.no(112)
        return super().CreateDirectoryW(name, *a)

    def ReadFile(self, h, buf, n, got, *a):
        """--unread: the disk cannot read the middle of that file in data\\pictures, and so nothing that goes over it"""
        f = self.handles[h]
        name = str(getattr(f, 'name', ''))
        if self.own.unread and 'HDD3' in name and name.endswith(self.own.unread) and f.tell() <= os.fstat(f.fileno()).st_size // 2 < f.tell() + n:
            if got: self.w32(got, 0)
            return self.no(23)                                # ERROR_CRC
        return super().ReadFile(h, buf, n, got, *a)

    slowed = False
    def WriteFile(self, h, buf, n, put, *a):
        """--slow-write: the disk takes long over data\\alive once. Both threads go on meanwhile.
        --full-at: no file on the disk grows any more"""
        f = self.handles[h]
        name = str(getattr(f, 'name', ''))
        slow = self.own.slow_write if name.endswith('alive') else None
        if slow and not self.slowed and self.now() >= slow[0]:
            self.slowed, end = True, self.now() + slow[1]
            while self.now() < end: self.rest(0.01)
        if self.own.full_at is not None and self.now() >= self.own.full_at and 'HDD3' in name and f.tell() + n > os.fstat(f.fileno()).st_size:
            if put: self.w32(put, 0)
            return self.no(112)
        return super().WriteFile(h, buf, n, put, *a)

    # ---- the clock: --pause holds the whole program ----
    def now(self):
        t = super().now()
        return t + self.own.pause[1] if self.own.pause and t >= self.own.pause[0] else t
    def utc(self): return time.time() + self.now() - super().now()
    def GetSystemTime(self, p, *a):
        if self.o.date: return super().GetSystemTime(p, *a)
        t = time.gmtime(self.utc())
        self.wr(p, struct.pack('<8H', t.tm_year, t.tm_mon, 0, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, 0))

    # ---- the car's signals ----
    def raw(self, what):
        return next((v for t, w, v in reversed(self.own.then) if w == what and t <= self.now()), getattr(self.own, f'raw_{what}'))

    def ends(self, what):
        if self.own.ends == what: print(f'sim: {what} ends the app', flush=True); os._exit(0)

    held = False
    def hold(self):
        """--slow: one answer of the car that takes long. The second thread goes on meanwhile"""
        if not self.own.slow or self.held or self.now() < self.own.slow[0]: return
        self.held = True
        self.take(self.own.slow[1])

    def take(self, seconds):
        end = self.now() + seconds
        while self.now() < end:
            if self.exit_code is not None: raise T.S.GuestExit(self.exit_code)      # the second thread has ended the program
            self.rest(0.01)

    def give(self, what, this, out):
        if this != SIGNALS or not self.ready: self.problem(f'{what} is asked of an object that is not the car signals, or not ready')
        self.ends(what)
        self.hold()
        self.wr(out, self.raw(what))

    def q_GetInstance_QVICIFCarSignal(self, *_): return SIGNALS
    def q_Initialize_QVICIFCarSignal(self, this, *_): self.ready = this == SIGNALS
    def q_GetInfo_QVICIFCarSignal(self, this, out, *_): self.give('live', this, out); return out
    def q_GetInfoExtension_QVICIFCarSignal(self, this, out, *_): self.give('more', this, out); return out

    # ---- the unit's settings. The kit's constructor writes 256 bytes into the object ----
    def q_0APS_UserDataSetting(self, this, *_): self.objects.add(this); return super().q_0APS_UserDataSetting(this)
    def q_1APS_UserDataSetting(self, this, *_): self.objects.discard(this); return 0
    def q_0APS_SystemSetting(self, this, *_):
        self.objects.add(this)
        return this
    def q_1APS_SystemSetting(self, this, *_):
        self.objects.remove(this)
        return 0

    def GetProcAddressW(self, mod, name, *_):
        if self.wstr(name).startswith(tuple(f'?Get{n}@' for n in self.own.lacks)) or '@QVICIFCarStat@@' in self.wstr(name) and not self.own.motion: return self.no(127)
        return super().GetProcAddressW(mod, name)

    def q_GetVINCurrent_APS_UserDataSetting(self, this, *_):
        if this not in self.objects: self.problem('model year asked without settings')
        if self.now() < self.own.profile_late: return 0
        vin = this + 64
        self.wr(vin, self.own.vin.encode() + b'\0')
        return vin

    def config(place):
        def read(self, this, *_):
            if this not in self.objects: self.problem('configuration asked without system settings')
            self.ends('profile')
            print(f'sim: configuration read {place}', flush=True)
            return 0xAB00 | (0 if place == 7 and self.now() < self.own.profile_late else self.own.codes[place])
        return read

    q_GetVehicleType_APS_SharedMemoryCarConfigGetter = config(0)
    q_GetEngine_APS_SharedMemoryCarConfigGetter = config(1)
    q_GetPropulsionType_APS_SharedMemoryCarConfigGetter = config(2)
    q_GetGearbox_APS_SharedMemoryCarConfigGetter = config(3)
    q_GetIHULevel_APS_SharedMemoryCarConfigGetter = config(4)
    q_GetRadioAmpAndSpeakerSystem_APS_SharedMemoryCarConfigGetter = config(5)
    q_GetSteeringWheelPosition_APS_SharedMemoryCarConfigGetter = config(6)
    q_GetCombinedInstrument_APS_SharedMemoryCarConfigGetter = config(7)
    q_GetHeadUpDisplay_APS_SharedMemoryCarConfigGetter = config(8)
    q_GetTelematicModule_APS_SharedMemoryCarConfigGetter = config(9)

    def setting(self, this):
        if this not in self.objects: self.problem('a setting is asked of an object that was not made')
        self.ends('settings')
        return struct.unpack('<4B2i', self.raw('settings'))
    def q_GetTirePressure_APS_UserDataSetting(self, this, wheel, *_): return 0xAB00 | self.setting(this)[wheel & 3]      # only the low byte counts
    def q_GetCurrentFuelConsumption_APS_UserDataSetting(self, this, *_): return self.setting(this)[4]
    def q_GetAvgFuelConsumption_APS_UserDataSetting(self, this, *_): return self.setting(this)[5]


    def weather_connect(self, *a): self.ends(self.weather_who); return super().weather_connect(*a)

    # ---- the position: --drive. A fix for each whole second of the satellites' clock, which comes some time later ----
    wanted, thunk, fix_n, fix_at = False, 0, 0, 0
    def q_RequestGNSSData_QVICIFLocation(self, this, on, *_): self.wanted = on & 0xFF == 1; self.fix_at = self.now() + self.own.first_fix; return super().q_RequestGNSSData_QVICIFLocation(this, on)

    def q_SetOffEventCallback_QVICIFLocation(self, *a): self.take(self.own.slow_end); return super().q_SetOffEventCallback_QVICIFLocation(*a)

    def fix(self, n):
        """24 bytes: where the car is n seconds after the start, on WGS 84, and the time, two seconds before midnight at first"""
        lat, lon, kmh, heading = self.own.drive
        way, a, f = n * kmh / 3.6, math.radians(heading), math.radians(lat)
        w = 1 - 0.00669437999 * math.sin(f) ** 2
        lat += math.degrees(way * math.cos(a) / (6378137 * (1 - 0.00669437999) / w ** 1.5))
        lon += math.degrees(way * math.sin(a) / (6378137 / w ** 0.5 * math.cos(f)))
        s = (86398 + n) % 86400
        day = (31, 12, 26) if n < 2 else (1, 1, 27)
        return struct.pack('<2i3H6B4B', round(lon * 3600000), round(lat * 3600000), 111, 222, 333, *day[::-1], s // 3600, s // 60 % 60, s % 60, 9, 0, 0, 0)

    # ---- the car's own speed and direction: --motion. Twice a second, in one number after the place ----
    watch, moves_at, stat_ready = 0, None, False
    def q_GetInstance_QVICIFCarStat(self, *_): return STAT
    def q_Initialize_QVICIFCarStat(self, this, *_): self.stat_ready = this == STAT
    def q_AddEventCallback_QVICIFCarStat(self, this, callback, *_):
        if this != STAT or not self.stat_ready: self.problem('the motion is asked of an object that is not the car stat, or not ready')
        self.watch = callback
        return 0xAB01                                         # only the low byte counts
    def q_RequestNotificationSetCarStat_QVICIFCarStat(self, this, on, *_): self.moves_at = self.now() + 0.5 if on == 1 else None
    def q_DeleteEventCallback_QVICIFCarStat(self, this, callback, *_):
        if callback != self.watch or self.moves_at is not None: self.problem('the motion loses a listener that it does not have, or that it still tells')
        self.watch = 0
        print('sim: nobody waits for the motion')
        return 0xAB01

    stalled, frame_at = False, 0
    def qt_next(self, *a):
        while self.own.event and self.own.event[0][0] <= self.now():      # --event: only the number of a QEvent is filled in, a short at its byte 8
            e = self.alloc(16)
            self.wr(e + 8, struct.pack('<H', self.own.event.pop(0)[1]))
            if not self.watcher: self.problem('the window gets an event, and nobody watches them'); continue
            self.todo.append((self.r32(self.r32(self.watcher) + 4 * 5), self.watcher, self.root_item or 0, e, 0))      # eventFilter: virtual function 5 of QObject
        if self.own.frames and self.visible and self.now() >= self.frame_at: self.update_wanted, self.frame_at = True, max(self.frame_at + 1 / self.own.frames, self.now() - 0.5)
        if self.own.stalls and not self.stalled and self.now() >= self.own.stalls[0]:      # --stalls: no events, and no call of the car is open
            self.stalled, end = True, self.now() + self.own.stalls[1]
            while self.now() < end: self.rest(0.01)
        moves = next((v for t, v in reversed(self.own.motion) if t <= self.now()), None)
        if moves and self.watch and self.moves_at is not None and self.now() >= self.moves_at:
            self.moves_at += 0.5
            self.ends('motion')
            self.wr(self.args, struct.pack('<I', self.watch) + (self.fix(self.fix_n)[:8] if self.own.drive else bytes(8)) + struct.pack('<2H', *moves[::-1]))
            return self.r32(self.r32(self.watch) + 4 * 3)
        more = self.own.fixes is None or self.fix_n < self.own.fixes
        if not (self.own.drive and more and self.fixes and self.wanted and self.now() >= self.fix_at + random.uniform(0.02, 0.3)): return super().qt_next(*a)
        self.ends('position')
        words = struct.unpack('<6I', self.fix(self.fix_n))
        self.fix_n += 1
        self.fix_at += 1
        if not self.thunk: self.thunk = self.alloc(64)
        # ARM: the words that find no room in registers go on the stack
        #   push {r4-r6, lr}; ldr r12, [pc, #20]; ldm r12, {r4-r6, r12}; sub sp, #24; stm sp, {r4-r6}; blx r12; add sp, #24; pop {r4-r6, pc}
        callback = self.fixes[0]
        self.wr(self.thunk, struct.pack('<9I', 0xE92D4070, 0xE59FC014, 0xE89C1070, 0xE24DD018, 0xE88D0070, 0xE12FFF3C, 0xE28DD018, 0xE8BD8070, self.thunk + 36)
                + struct.pack('<4I', *words[3:], self.r32(self.r32(callback) + 4)))
        self.wr(self.args, struct.pack('<4I', callback, *words[:3]))
        return self.thunk


def options():
    ap = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parts = lambda s: s.split(',')
    ap.add_argument('--raw-live', type=bytes.fromhex, default=LIVE, metavar='HEX', help='what GetInfo writes; another size than 40 bytes too')
    ap.add_argument('--raw-more', type=bytes.fromhex, default=MORE, metavar='HEX', help='what GetInfoExtension writes; another size than 14 bytes too')
    ap.add_argument('--raw-settings', type=bytes.fromhex, default=SETTINGS, metavar='HEX', help='4 tyres, and the fuel use now and on average as two int')
    ap.add_argument('--then', action='append', default=[], type=lambda s: (float(parts(s)[0]), parts(s)[1], bytes.fromhex(parts(s)[2])), metavar='T,live|more|settings,HEX', help='from then on')
    ap.add_argument('--drive', type=lambda s: tuple(map(float, parts(s))), metavar='LAT,LON,KMH,HEADING', help='the car drives straight on from there, and tells its position once a second')
    ap.add_argument('--first-fix', type=float, default=1, metavar='SECONDS', help='with --drive: how long after it was asked for the first position comes')
    ap.add_argument('--fixes', type=int, metavar='N', help='with --drive: it tells its position N times, then no more')
    ap.add_argument('--motion', action='append', default=[], type=lambda s: (float(parts(s)[0]), None if parts(s)[1] == 'none' else (int(parts(s)[1]), round(float(parts(s)[2]) * 10))), metavar='T,KMH,HEADING|T,none',
                    help='from then on the car itself says how fast it goes and which way, or nothing')
    ap.add_argument('--weather', choices=weather_sim.SCENES, default='names', help='what Open-Meteo does when it is asked. names: there is no network')
    ap.add_argument('--packs', type=lambda s: [weather_sim.PACK_SCENES[weather_sim.PACK_SCENES.index(p)] for p in parts(s)], default=['names'], metavar='SCENE,...', help='what the server of the pictures does at each request, and at all after the last')
    ap.add_argument('--pack-files', metavar='DIR', help='the packs that it has')
    ap.add_argument('--permit', choices=permit_sim.SCENES, default='given', help='what the unit says when it is asked to let the weather or a pack out')
    ap.add_argument('--firewall', choices=firewall_sim.SCENES, help='what comes of a rule in the unit\'s firewall, after --weather or --packs blocked. Without it any rule is a problem')
    ap.add_argument('--lacks', type=lambda s: s.split(','), default=[], metavar='NAME,...', help="the unit's DLLs have no function Get<NAME>")
    ap.add_argument('--codes', type=lambda s: [int(n) for n in s.split(',')], default=[42, 23, 3, 5, 4, 7, 1, 2, 0, 255], metavar='TEN', help="the car's codes for its equipment, in the order of ProfileField in host/sources.h")
    ap.add_argument('--profile-late', type=float, default=0, metavar='SECONDS', help='so long the unit has no VIN yet and says 0 for the kind of its driver display')
    ap.add_argument('--vin', default='TESTONLY0L1234567', help="the car's VIN. Its tenth character stands for the model year")
    ap.add_argument('--ends', choices=(*RAW, 'profile', 'position', 'motion', 'weather', 'packs', 'provider'), help='asking for it ends the app; provider: Qt ends it when it is given the image provider')
    ap.add_argument('--picture', action='append', default=[], type=lambda s: (float(parts(s)[0]), parts(s)[1], *map(int, (parts(s) + ['0', '0'])[2:4])), metavar='T,NAME[,WIDE,HIGH]',
                    help='the page asks the image provider for it, at most so large. Its points go into picture-N beside the root, N from 0')
    ap.add_argument('--qt-lacks', action='append', default=[], metavar='NAME', help="Qt's DLLs do not export this name, one of provider_sim.QT")
    ap.add_argument('--slow', type=lambda s: tuple(map(float, parts(s))), metavar='T,SECONDS', help='one answer of the car takes as long')
    ap.add_argument('--slow-end', type=float, default=0, metavar='SECONDS', help='the car takes as long until nobody waits for the position any more')
    ap.add_argument('--loads', type=float, default=0.3, metavar='SECONDS', help='the page needs as long to load the pictures it was given')
    ap.add_argument('--free-unknown', action='store_true', help='no volume says how much of it is free')
    ap.add_argument('--folder-fails', metavar='NAME', help='the first time that a folder of this name is made, the disk is full')
    ap.add_argument('--gone', metavar='NAME', help='the file of this name in data\\pictures is gone when it is first opened')
    ap.add_argument('--unread', metavar='NAME', help='the disk cannot read the middle of this file in data\\pictures')
    ap.add_argument('--stick-at', type=float, default=0, metavar='T', help='until then the unit shows no USB stick')
    ap.add_argument('--full-at', type=float, metavar='T', help='from then on the disk is full: a file can be made, but none takes more bytes than it has')
    ap.add_argument('--slow-write', type=lambda s: tuple(map(float, parts(s))), metavar='T,SECONDS', help='the first write of data\\alive after T takes as long')
    ap.add_argument('--frames', type=float, metavar='N', help='something on the page moves: Qt draws N frames a second')
    ap.add_argument('--event', action='append', default=[], type=lambda s: (float(parts(s)[0]), int(parts(s)[1])), metavar='T,NUMBER', help="the window gets an event, by QEvent's number")
    ap.add_argument('--stalls', type=lambda s: tuple(map(float, parts(s))), metavar='T,SECONDS', help="the unit gives Qt's thread nothing to do for so long; the second thread goes on")
    ap.add_argument('--pause', type=lambda s: tuple(map(float, parts(s))), metavar='T,SECONDS', help='the unit holds the program: all its clocks jump')
    ap.add_argument('--marks-stay', type=float, default=0, metavar='SECONDS', help='so long the disk refuses to delete a mark')
    own, rest = ap.parse_known_args()
    own.then.sort(key=lambda e: e[0])
    own.motion.sort(key=lambda e: e[0])
    own.event.sort(key=lambda e: e[0])
    own.picture.sort(key=lambda e: e[0])
    return own, rest


if __name__ == '__main__':
    CarSim.own, rest = options()
    sys.argv[1:] = rest
    T.TileSim = CarSim
    T.main()
