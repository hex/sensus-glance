#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["unicorn>=2.1", "glfw>=2.7"]
# ///
# SPDX-License-Identifier: GPL-3.0-only
"""car_sim - the kit's tile simulator with a car in it: QtVictoriaIF.dll's car signals and position, and AppSettingLib.dll's tyres and fuel.

It takes every option of kit/sim/ihu-tile-sim.py, and those below. Without any of them the car stands, shut, and gives no position.
The stand-ins follow what was read in one IHU 3.0. They are no proof of what a car does."""
import argparse
import importlib.util
import os
import struct
import sys
from pathlib import Path

KIT = Path(os.environ.get('KIT') or Path(__file__).resolve().parents[1] / 'kit')
spec = importlib.util.spec_from_file_location('ihu_tile_sim', KIT / 'sim/ihu-tile-sim.py')
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

SIGNALS, USER_SETTING = 0x7011, 'APS_UserDataSetting'
LIVE = struct.pack('<ib4B3x7i', 2, 0, 1, 1, 1, 1, 0, 0, 0, 97, 33, 506, 750)
MORE = bytes([2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0])
SETTINGS = struct.pack('<4B2i', 104, 105, 103, 106, 90, 97)
RAW = ('live', 'more', 'settings')


class CarSim(T.TileSim):
    car = None                                                # the options below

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
        return super().q_setProperty_QObject(o, name, v)

    # ---- the clock: --pause holds the whole program ----
    def now(self):
        t = super().now()
        return t + self.car.pause[1] if self.car.pause and t >= self.car.pause[0] else t

    # ---- the car's signals ----
    def raw(self, what):
        return next((v for t, w, v in reversed(self.car.then) if w == what and t <= self.now()), getattr(self.car, what))

    def ends(self, what):
        if self.car.ends == what: print(f'sim: {what} ends the app', flush=True); os._exit(0)

    held = False
    def hold(self):
        """--slow: one answer of the car that takes long. The second thread goes on meanwhile"""
        if not self.car.slow or self.held or self.now() < self.car.slow[0]: return
        self.held, end = True, self.now() + self.car.slow[1]
        while self.now() < end: self.rest(0.01)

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
    def setting(self, this):
        if this not in self.objects: self.problem('a setting is asked of an object that was not made')
        self.ends('settings')
        return struct.unpack('<4B2i', self.raw('settings'))
    def q_GetTirePressure_APS_UserDataSetting(self, this, wheel, *_): return 0xAB00 | self.setting(this)[wheel & 3]      # only the low byte counts
    def q_GetCurrentFuelConsumption_APS_UserDataSetting(self, this, *_): return self.setting(this)[4]
    def q_GetAvgFuelConsumption_APS_UserDataSetting(self, this, *_): return self.setting(this)[5]


def options():
    ap = argparse.ArgumentParser(add_help=False)
    parts = lambda s: s.split(',')
    ap.add_argument('--live', type=bytes.fromhex, default=LIVE, metavar='HEX', help='what GetInfo writes; another size than 40 bytes too')
    ap.add_argument('--more', type=bytes.fromhex, default=MORE, metavar='HEX', help='what GetInfoExtension writes; another size than 14 bytes too')
    ap.add_argument('--settings', type=bytes.fromhex, default=SETTINGS, metavar='HEX', help='4 tyres, and the fuel use now and on average as two int')
    ap.add_argument('--then', action='append', default=[], type=lambda s: (float(parts(s)[0]), parts(s)[1], bytes.fromhex(parts(s)[2])), metavar='T,live|more|settings,HEX', help='from then on')
    ap.add_argument('--ends', choices=(*RAW, 'position'), help='asking for it ends the app')
    ap.add_argument('--slow', type=lambda s: tuple(map(float, parts(s))), metavar='T,SECONDS', help='one answer of the car takes as long')
    ap.add_argument('--pause', type=lambda s: tuple(map(float, parts(s))), metavar='T,SECONDS', help='the unit holds the program: all its clocks jump')
    car, rest = ap.parse_known_args()
    car.then.sort(key=lambda e: e[0])
    return car, rest


if __name__ == '__main__':
    CarSim.car, rest = options()
    sys.argv[1:] = rest
    T.TileSim = CarSim
    T.main()
