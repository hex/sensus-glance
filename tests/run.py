#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs the built program in the kit's simulator with a car (car_sim.py), and qml/ in the PC's Qt 6 with a stand-in for the program.

  run.py package-folder/ output-folder/ [part...]

kit/sim/ihu_app.py has the helpers and says what this cannot show."""
import ctypes
import hashlib
import io
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOUR_UNKNOWN, HOUR_DAY, HOUR_NIGHT, HOUR_DUSK = 0, 1, 2, 3        # host/decode.h
KIT = Path(os.environ.get('KIT') or HERE.parent / 'kit')
sys.path.insert(0, str(KIT / 'sim'))
import ihu_app  # noqa: E402
import ihu_logs  # noqa: E402
import ihu_loop  # noqa: E402
import ihu_trouble  # noqa: E402
import provider_sim  # noqa: E402

for part in (ihu_app, ihu_logs, ihu_loop, ihu_trouble): part.SIM = HERE / 'car_sim.py'      # the kit's checks run with a car too
app = ihu_app.App(sys.argv[1], sys.argv[2], sys.argv[3:])
VERSION = re.search(r'^VersionName\s*=\s*([^\s;]+)', (HERE.parent / 'app.conf').read_text(), re.M)[1].encode()      # what the program puts into its marks


AT_ONCE = threading.Semaphore(16)                                # runs of the simulator, but for those in the kit's loop, trouble and logs: they mostly wait for its clock, but each needs memory
one_run = app.unit


LIST = json.loads((HERE.parent / 'pictures/list.json').read_text())
ALL_PACKS = tuple({p['road']: p for p in LIST['packs']})         # the roads that have one, and '' for the still pictures


def unit(name, args, before=None, packs=('',), **more):
    """packs: the packs of pictures that are on the unit's disk, by their roads. The program knows them by name and size, so there is nothing in them"""
    def on_the_disk(root):
        for p in LIST['packs']:
            if p['road'] not in packs: continue
            file = app.data(name) / f'pictures/{p["name"]}.pack'
            file.parent.mkdir(exist_ok=True)
            with file.open('wb') as f: f.truncate(p['bytes'])
        if before: before(root)
    with AT_ONCE: return one_run(name, args, on_the_disk, **more)


app.unit = unit


def side_by_side(*runs):
    """these functions at once -> all that is wrong. None may use a run's name of another one: runs of one name share a disk"""
    with ThreadPoolExecutor(len(runs)) as pool: return [b for bad in pool.map(lambda run: run(), runs) for b in bad]


def unlike(what, got, want): return [] if got == want else [f'{what}: {got!r}, not {want!r}']


def live(units=(0, 0, 0), distance=750, hour=1):
    """the 40 bytes of GetInfo"""
    return struct.pack('<ib4B3x7i', hour, 15, 1, 1, 1, 1, *units, 97, 33, 506, distance)


def built_here(name, *others):
    """host/<name>.c and what it calls, which know no Windows, built for this computer -> (the library, what is wrong)"""
    lib = app.out / f'{name}-{threading.get_ident()}.so'         # two parts may build the same at once
    p = subprocess.run(['clang', '-shared', '-fPIC', '-Wall', '-Werror', '-o', str(lib), *(str(HERE.parent / f'host/{n}.c') for n in (name, *others))], capture_output=True, text=True)
    return (None, [p.stderr]) if p.returncode else (ctypes.CDLL(str(lib)), [])


def decode():
    """host/decode.c, built for this computer: what the raw bytes mean"""
    pair = ctypes.c_int * 2                                         # known, value
    class Blocks(ctypes.Structure): _fields_ = [(n, ctypes.c_char_p) for n in ('live', 'more', 'settings', 'shut')]
    class Snapshot(ctypes.Structure): _fields_ = [('tyre', pair * 4), ('fuel_now', pair), ('fuel_average', pair), ('range', pair), ('hour', ctypes.c_int), ('part', ctypes.c_int * 10)]
    lib, why = built_here('decode')
    if why: return why
    def of(**blocks):
        s = Snapshot()
        lib.decode(ctypes.byref(Blocks(**blocks)), ctypes.byref(s))
        return s
    settings = lambda tyres=(104, 105, 103, 106), now=90, average=97: of(settings=struct.pack('<4B2i', *tyres, now, average))
    tyres = lambda *raw: [tuple(t) for t in settings(tyres=raw).tyre]
    fuel = lambda now, average: (tuple((s := settings(now=now, average=average)).fuel_now), tuple(s.fuel_average))
    distance = lambda *units: tuple(of(live=live(units)).range)
    hour = lambda b: of(live=live(hour=b)).hour
    parts = lambda more, shut: list(of(more=bytes(more), shut=shut and bytes(shut)).part)
    nothing = of()
    shut, unknown, is_shut, is_open = [2, 1, 1, 1, 1, 1, 1, 1, 1, 1], 0, 1, 2
    return (unlike('tyres 104, 255, 39, 161', tyres(104, 255, 39, 161), [(1, 2600), (0, 0), (1, 975), (0, 0)])
            + unlike('tyres 40, 160, 103, 108', tyres(40, 160, 103, 108), [(1, 1000), (1, 4000), (1, 2575), (1, 2700)])
            + unlike('tyres 0, 1', tyres(0, 1, 104, 104)[:2], [(0, 0), (1, 25)])
            + unlike('range', distance(0, 0, 0), (1, 750))
            + unlike('range, one unit known', distance(4, 2, 1), (1, 750))
            + unlike('range, no unit known', distance(4, 2, 2), (0, 0))
            + unlike('parts without a baseline', parts(shut + [0] * 4, None), [unknown] * 10)
            + unlike('parts as in the baseline, with another climate', parts(shut + [5, 5, 1, 0], shut), [is_shut] * 10)
            + unlike('door 1 and the roof differ', parts([1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0], shut), [is_open] + [is_shut] * 8 + [is_open])
            + unlike('ten zeros where the parts should be', parts([0] * 14, shut), [unknown] * 10)
            + unlike('fuel now, average', fuel(90, 97), ((1, 90), (1, 97)))
            + unlike('fuel 1, 999', fuel(1, 999), ((1, 1), (1, 999)))
            + unlike('fuel 0, 1000', fuel(0, 1000), ((0, 0), (0, 0)))
            + unlike('fuel -1, 97', fuel(-1, 97), ((0, 0), (1, 97)))
            + unlike('hour of 1, 2, 0, 3, -1', [hour(b) for b in (1, 2, 0, 3, -1)], [HOUR_DAY, HOUR_NIGHT, HOUR_UNKNOWN, HOUR_UNKNOWN, HOUR_UNKNOWN])
            + unlike('nothing is given', ([tuple(t) for t in nothing.tyre], tuple(nothing.fuel_now), tuple(nothing.fuel_average), tuple(nothing.range), nothing.hour, list(nothing.part)),
                     ([(0, 0)] * 4, (0, 0), (0, 0), (0, 0), HOUR_UNKNOWN, [unknown] * 10)))


def heading():
    """host/motion.c, built for this computer: which way the car goes. 1000 thousandths of an arcsecond of latitude are 30.9 m; at 60 degrees north
    those of longitude are half as long. 0 is north, 90 east; under 5 km/h, and three seconds after the last place, it is not known"""
    class Place(ctypes.Structure): _fields_ = [(n, ctypes.c_int) for n in ('longitude', 'latitude', 'second')]
    class Motion(ctypes.Structure): _fields_ = [('at', Place * 4), ('count', ctypes.c_int), ('came', ctypes.c_uint)]
    class Heading(ctypes.Structure): _fields_ = [('known', ctypes.c_int), ('degrees', ctypes.c_int)]
    lib, why = built_here('motion')
    if why: return why
    lib.motion_add.argtypes, lib.motion_heading.argtypes, lib.motion_heading.restype = [ctypes.POINTER(Motion), Place, ctypes.c_uint], [ctypes.POINTER(Motion), ctypes.c_uint], Heading
    def goes(north, east, latitude=60, later=0):
        """two seconds from one place to the next, asked `later` ms after the second"""
        m, start = Motion(), latitude * 3600000
        lib.motion_add(ctypes.byref(m), Place(90000000, start, 10), 5000)
        lib.motion_add(ctypes.byref(m), Place(90000000 + east, start + north, 12), 7000)
        h = lib.motion_heading(ctypes.byref(m), 7000 + later)
        return h.degrees if h.known else None
    n = 1000
    bad = unlike('north, east, south, west', [goes(n, 0), goes(0, 2 * n), goes(-n, 0), goes(0, -2 * n)], [0, 90, 180, 270])
    bad += unlike('north-east, south-east, south-west, north-west', [goes(n, 2 * n), goes(-n, 2 * n), goes(-n, -2 * n), goes(n, -2 * n)], [45, 135, 225, 315])
    bad += unlike('30 degrees, 60 degrees, and a hair west of north', [goes(1732, 2000), goes(1000, 3464), goes(5000, -20)], [30, 60, 0])
    bad += unlike('south of the equator', goes(n, 2 * n, latitude=-60), 45)
    bad += unlike('at 5 km/h and at 4', [goes(90, 0), goes(72, 0)], [0, None])                      # 90 are 2.78 m, in two seconds
    return bad + unlike('3 s and 3.1 s after the last place', [goes(n, 0, later=3000), goes(n, 0, later=3100)], [0, None]) + unlike('standing', goes(0, 0), None)


def told():
    """host/motion.c, built for this computer: whose speed the page gets, one place a second and the car's own number with it. What can go wrong unnoticed: a number in another unit is shown as km/h;
    the car's 0 stands while it drives; when one source takes over from the other, a car that stands seems to drive; because the places are late, a right number is dropped or a wrong one believed"""
    class Place(ctypes.Structure): _fields_ = [(n, ctypes.c_int) for n in ('longitude', 'latitude', 'second')]
    class Motion(ctypes.Structure): _fields_ = [('at', Place * 4), ('count', ctypes.c_int), ('came', ctypes.c_uint)]
    class Told(ctypes.Structure): _fields_ = [(n, ctypes.c_int) for n in ('kmh', 'degrees')] + [('came', ctypes.c_uint)] + [(n, ctypes.c_int) for n in ('believed', 'row', 'steady_kmh', 'steady_degrees')] + [('steady', ctypes.c_uint), ('stood', ctypes.c_uint), ('drives', ctypes.c_int), ('own_m', ctypes.c_double), ('places_m', ctypes.c_double), ('turns', ctypes.c_int), ('along', ctypes.c_int), ('moved', ctypes.c_int)]
    class Known(ctypes.Structure): _fields_ = [('known', ctypes.c_int), ('value', ctypes.c_int)]
    lib, why = built_here('motion')
    if why: return why
    lib.motion_add.argtypes = [ctypes.POINTER(Motion), Place, ctypes.c_uint]
    lib.told_speed.restype = lib.told_heading.restype = Known
    def shown(*parts, ask=lib.told_speed, late=0, off=((0, 0),)):
        """parts: (seconds, km/h by the places, the car's number, its tenths of a degree), all of it to the north, and each place comes late by so many seconds
        and lies off the car by so many metres to the north and to the east, one pair after the other
        -> what the page gets after each second, the same again left out, and all of it"""
        m, t, north, now, got = Motion(), Told(), [100000000.0], 100000, []
        for seconds, places, number, *tenths in parts:
            for _ in range(seconds):
                now += 1000
                north.append(north[-1] + places / 3.6 / 0.0308874796)           # metres of a thousandth of an arcsecond
                if number is not None: lib.told_add(ctypes.byref(t), ctypes.c_uint(number << 16 | (tenths or [0])[0]), ctypes.c_uint(now))
                if len(north) > late + 1:
                    up, side = off[len(north) % len(off)]
                    lib.motion_add(ctypes.byref(m), Place(90000000 + round(side / 0.0273), round(north[-1 - late] + up / 0.0308874796), now // 1000 - late), now)
                    lib.told_weigh(ctypes.byref(t), ctypes.byref(m), ctypes.c_uint(now))
                k = ask(ctypes.byref(t), ctypes.byref(m), ctypes.c_uint(now))
                got.append(k.value if k.known else None)
        return [v for i, v in enumerate(got) if not i or v != got[i - 1]], got
    drives, each = (14, 50, 52), lambda speeds, unit=1: [(1, v, round(v / unit)) for v in speeds]
    trip = each([50] * 14 + [40, 30, 20, 10, *[0] * 5, 7, 14, 21, 28, 35, 42, 49, 50, 50] * 5 + [120] * 9 + [100, 80, 60, 40, 20] + [0] * 9)
    away = [25] * 3 + [35, 45, 56, 68, 79] + [90] * 30
    stop = (14, 100, 100), (1, 90, 80), (1, 70, 60), (1, 50, 40), (1, 30, 20), (1, 10, 0), (12, 0, None)
    twice, halts = Motion(), ((5, 50, 52), (1, 30, 20), (1, 10, 0), (12, 4, 0))
    # 2.25 km through a city in 400 s: every 112 m it stands for seven seconds, and never keeps a speed for six. The car's number is 2 more than it drives
    block = [9, 18, 27, 36, 45, 45, 45, 45, 45, 36, 27, 18, 9, *[0] * 7]
    city, astray = [(1, v, v and v + 2) for v in block * 20], ((2, -3), (-3, 1), (1, 3), (-2, -2), (3, 2), (0, -3), (-1, 0))
    # the way alone decides in these: 180 and 150 km/h in turns, three seconds each, are never steady. 1500 m at 165 km/h take 33 s, and the places are behind by their delay
    fast, own = [180, 180, 180, 150, 150, 150], lambda got, said: next((i for i, (g, (_, _, n)) in enumerate(zip(got, said)) if n and g == n), None)      # the first second with the car's number on the page
    brakes = each(fast * 7 + [144, 108, 72, 36, *[0] * 10] + [60, 60, 60, 90, 90, 90] * 4, 1 / 1.04)
    slows = [(1, 180, None)] * 10 + [(1, v, v + 2) for v in [180] * 3 + [150] * 3 + [120] * 3 + [90] * 3 + [60, 60, 60, 45, 45, 45] * 20]
    stays = lambda got, n: any(got[i:i + 5] == [n] * 5 for i in range(len(got)))      # the five seconds at 45 km/h, as the car says them
    off_fast = [0] * 5 + [30, 60, 90, 120, 150] + fast * 14
    parked = [(1, 0, 0)] * 59 + [(1, 72, 0)]
    return (unlike('the car says 52, the places 50', shown(drives)[1], [None, *[50] * 9, 52, 52, 52, 52])
            + unlike('the last 450 m of a city drive, with places up to 3 s late and 3 m off', [shown(*city, late=n, off=astray)[1][-80:] for n in range(4)], [[v and v + 2 for v in block * 4]] * 4)
            + unlike('and after an hour in which it was parked and its places jumped 20 m every minute', shown(*parked * 60, *city, late=3, off=astray)[1][-80:], [v and v + 2 for v in block * 4])
            + unlike('the same drive, the way 90 degrees beside: never the car\'s 47', [stays(shown(*((1, v, n, 900) for _, v, n in city), late=n, off=astray)[1], 47) for n in range(4)], [False] * 4)
            + unlike('a number 4 % too high counts after 1500 m, with a hard stop from 180 behind it', [own(shown(*brakes, late=n)[1], brakes) for n in range(4)], [33, 34, 35, 36])
            + unlike('and is on the page after the stop', shown(*brakes, late=3)[1][-12:], [62, 62, 62, 94, 94, 94] * 2)
            + unlike('it begins at 180 and slows down: the places have 225 m more at the most', [own(shown(*slows, late=n)[1], slows) for n in range(4)], [91, 88, 86, 83])
            + unlike('miles, knots and metres a second, driving off hard to 180, and 3.8 km on', [[own(shown(*(said := each(off_fast, unit)), late=n)[1], said) for n in range(4)] for unit in (1.609, 1.852, 3.6)], [[None] * 4] * 3)
            + unlike('miles, twice through the city: never the car\'s 28', [stays(shown(*each(block * 40, 1.609), late=n, off=astray)[1], 28) for n in range(4)], [False] * 4)
            + unlike('a tenth of a km/h for 2 km, and a hundredth', [shown((300, 25, 250))[0], shown((3000, 3, 300))[0]], [[None, 25], [None, 3]])
            + unlike('miles, metres a second, a hundredth of a km/h', [shown((30, 50, n))[0] for n in (31, 14, 5000)], [[None, 50]] * 3)
            + unlike('a tenth of a km/h, at 25', shown((30, 25, 250))[0], [None, 25])
            + unlike('the way 90 degrees beside, and one of no compass', [shown((30, 50, 52, w))[0] for w in (900, 3601)], [[None, 50]] * 2)
            + unlike('too slow to tell', shown((30, 15, 16))[0], [None, 15])
            + unlike('the way north by the places, 5 degrees by the car, also while it stands', shown((14, 50, 52, 50), (9, 0, 0, 50), ask=lib.told_heading)[0], [None, 0, 5])
            + unlike('the way by the car is beside it later', shown(drives, (20, 50, 52, 900), ask=lib.told_heading)[0], [None, 0, 90, 0])
            + unlike('the car says 0 and drives', shown(drives, (14, 50, 0))[1][14:], [*[0] * 10, 50, 50, 50, 50])
            + unlike('a number of no car in between', shown(drives, (2, 50, 400), (2, 50, 52))[1][14:], [52, 52, 52, 52])
            + unlike('it brakes, stands and drives off five times, and stops hard from 120, with places up to 3 s late', [shown(*trip, late=n)[1][16:] for n in range(4)], [[v for _, v, _ in trip][16:]] * 4)
            + unlike('miles, driving off with places up to 3 s late', [shown(*each(away, 1.609), late=n)[1] for n in range(4)], [shown(*((1, v, None) for v in away), late=n)[1] for n in range(4)])
            + unlike('it is not believed yet, has said 52, and stops: its 0 at once, with places 3 s late that then wander at 4', shown(*halts, late=3)[1][6:], [0] * 13)
            + unlike('and no heading beside that 0', shown(*halts, ask=lib.told_heading, late=3)[1][6:], [None] * 13)
            + unlike('it has never said another number than 0, and the places wander at 4', shown((10, 4, 0))[0], [None, 4])
            + unlike('not believed yet, it says 0 and drives at 50: the fifth place has the say', shown((5, 50, 52), (10, 50, 0))[1][5:], [0, 0, 0, 0, 50, 50, 50, 50, 50, 50])
            + unlike('not believed yet, it says 0 and falls silent: the places again after three seconds', shown((5, 50, 52), (5, 0, 0), (6, 4, None))[1][5:], [0] * 8 + [4] * 3)
            + unlike('a place comes, and the same again', [lib.motion_add(ctypes.byref(twice), Place(1, 1, 10), n) for n in (1000, 1200)], [1, 0])
            + unlike('it falls silent', shown(drives, (6, 50, None))[1][14:], [52, 52, 52, 50, 50, 50])
            + unlike('it is parked, and the places jump 20 m twice, a minute apart', shown(drives, (10, 0, 0), (1, 72, 0), (60, 0, 0), (1, 72, 0), (20, 0, 0))[1][14:], [0] * 92)
            + unlike('it brakes, and falls silent as it stops, with places 3 s late; then it drives off', shown(*stop, (9, 30, None), late=3)[1][18:], [*[0] * 16, 10, 20, *[30] * 4])
            + unlike('and its heading ends three seconds after its last number', shown(*stop, ask=lib.told_heading, late=3)[1][18:], [*[0] * 4, *[None] * 9])
            + unlike('it stands and falls silent, and the places wander at 4; it drives off, and creeps at 4', shown(drives, (6, 0, 0), (9, 4, None), (9, 30, None), (9, 4, None))[1][14::3], [0, 0, 0, 0, 0, 13, 30, 30, 21, 4, 4]))


def sky():
    """host/sky.c, built for this computer: the sun is low from half an hour before it rises or sets until half an hour after. Berlin, 29 and 30 December 2026.
    Worked out from the place, it is the same to within four minutes"""
    class Weather(ctypes.Structure): _fields_ = [('temperature', ctypes.c_int), ('sky', ctypes.c_int), ('cover', ctypes.c_int), ('time', ctypes.c_uint), ('sunrise', ctypes.c_uint * 2), ('sunset', ctypes.c_uint * 2)]
    lib, why = built_here('sky', 'moon')
    if why: return why
    w = Weather(sunrise=(1798528632, 1798615033), sunset=(1798556380, 1798642836))
    at = lambda *times: [lib.sky_hour(ctypes.byref(w), ctypes.c_uint(t)) for t in times]
    seen_from = lambda *times: [lib.sun_hour(ctypes.c_uint(t), 525, 134) for t in times]
    around = lambda t: (t - 1800 - 240, t - 1800 + 240, t + 1800 - 240, t + 1800 + 240)
    return (unlike('the morning by the place', seen_from(*around(1798528632)), [HOUR_NIGHT, HOUR_DUSK, HOUR_DUSK, HOUR_DAY])
            + unlike('the evening by the place', seen_from(*around(1798556380)), [HOUR_DAY, HOUR_DUSK, HOUR_DUSK, HOUR_NIGHT])
            + unlike('midnight and noon by the place', seen_from(1798588800, 1798628400), [HOUR_NIGHT, HOUR_DAY])
            + unlike('the morning of the first day', at(1798526832, 1798526833, 1798530431, 1798530432), [HOUR_NIGHT, HOUR_DUSK, HOUR_DUSK, HOUR_DAY])
            + unlike('its evening', at(1798554580, 1798554581, 1798558179, 1798558180), [HOUR_DAY, HOUR_DUSK, HOUR_DUSK, HOUR_NIGHT])
            + unlike('midnight, and the second day at sunrise, noon and sunset', at(1798588800, 1798615033, 1798628400, 1798642836), [HOUR_NIGHT, HOUR_DUSK, HOUR_DAY, HOUR_DUSK]))


def own_test(name):
    """tests/<name>.c with host/<name>.c, built for this computer: it says itself what may go wrong"""
    exe = app.out / name
    p = subprocess.run(['clang', '-Wall', '-Werror', f'-I{HERE.parent / "host"}', '-o', str(exe), str(HERE / f'{name}.c'), str(HERE.parent / f'host/{name}.c'), '-lm'], capture_output=True, text=True)
    if not p.returncode: p = subprocess.run([str(exe)], capture_output=True, text=True)
    return [p.stderr] if p.returncode else []


def gets(log, name):
    """what the page is told of one property, one after the other, the same again left out"""
    told = re.findall(rf'^sim: main\.qml gets {name}(?: (.*))?$', log, re.M)
    return [t for i, t in enumerate(told) if not i or t != told[i - 1]]


def lacks(log, *texts): return [f'no {t!r} in the log' for t in texts if t not in log]


SCENERY_MARKS = 'asking-pictures', 'asking-road'
def marks(name): return [f.name for f in app.data(name).glob('asking-*') if f.name not in (*SCENERY_MARKS, 'asking-packs')]      # of the car's sources
def scenery_marks(name): return sorted(f.name for f in app.data(name).glob('asking-*') if f.name in SCENERY_MARKS)


def skipped():
    """what ended the app is left out from then on, the rest is still read, and another version tries it again"""
    log, bad, _ = app.unit('skipped', '--ends live --exit-after 4')
    bad += lacks(log, 'sim: live ends the app')
    log, more, _ = app.unit('skipped', '--ends live --exit-after 4')
    bad += more + ['LIVE is asked again'] * ('sim: live ends the app' in log)
    bad += lacks(log, '[live] Left out: the app ended while asking it', 'main.qml gets liveSays Left out: the app ended while asking it', '[more] Works', '[settings] tyres 104 105 103 106 fuel 90 97')
    mark = app.data('skipped') / 'asking-live'
    bad += unlike('the mark', mark.exists() and mark.read_bytes(), VERSION)
    mark.write_bytes(b'0.0.9')
    log, more, _ = app.unit('skipped', '--drive=50.1,20.1,50,90 --exit-after 4')
    bad += more + lacks(log, '[live] Works') + ['the mark is left'] * mark.exists()
    # the position can only end the app in its call back, long after it was asked for. One such end may be the car that was switched off, so it takes two
    for _ in range(2):
        log, more, _ = app.unit('skipped-position', '--drive=50.1,20.1,50,90 --ends position --exit-after 4')
        bad += more + lacks(log, 'sim: position ends the app')
    log, more, _ = app.unit('skipped-position', '--drive=50.1,20.1,50,90 --ends position --exit-after 4')
    bad += more + ['POSITION is asked again'] * ('sim: position ends the app' in log) + lacks(log, '[position] Left out: the app ended while asking it', '[live] Works')
    # a first call back that would come when the mark has gone finds nobody waiting for it
    log, more, _ = app.unit('skipped-late', '--drive=50.1,20.1,50,90 --first-fix 32 --ends position --exit-after 36')
    bad += more + ['a position that came after 30 s ended the app'] * ('sim: position ends the app' in log) + [f'{m} is left' for m in marks('skipped-late')]
    return bad + lacks(log, '[position] Asked, nothing in 30 s', 'sim: nobody waits for the position', '--exit-after reached')


def absent():
    """without either DLL the app runs, and the page is told"""
    log, bad, _ = app.unit('absent', '--without qtvictoriaif.dll --without appsettinglib.dll --exit-after 4')
    return bad + lacks(log, *(f'main.qml gets {s}Says This unit does not have it' for s in ('live', 'more', 'settings')), '--exit-after reached') + ['a mark is left'] * bool(marks('absent'))


def odd():
    """a getter that writes more than is known harms nothing, and nothing of it is decoded"""
    def baseline(root): (app.data(root.parent.name) / 'shut').write_bytes(bytes([1, 1, 1, 1, 1, 1, 1, 1, 1, 1]))      # door 1 is another
    log, bad, _ = app.unit('odd-control', '--exit-after 4', baseline)
    decoded = 'main.qml gets range 750', 'main.qml gets partsOpen 1'
    bad += lacks(log, *decoded, 'main.qml gets tyre1 2600', 'main.qml gets tyreRaw4 106')
    # the bytes that are too many equal what the app fills its memory with before it asks
    log, more, _ = app.unit('odd', f'--raw-live {live().hex()}{"5a" * 24} --raw-more 0201010101010101010100000000{"a5" * 50} --exit-after 4', baseline)
    bad += more + [f'{t!r} is in the log' for t in decoded if t in log]
    return bad + lacks(log, 'main.qml gets liveSays 64 bytes, not 40: raw only', 'main.qml gets moreSays 64 bytes, not 14: raw only',
                       '[live] 64 bytes: 01 00 00 00 0f 01 01 01 01', '[settings] Works', '--exit-after reached')


def other_unit():
    """on another unit than a 3.2 none of the car's functions is called"""
    asked = 'sim: the car is asked: '
    log, bad, _ = app.unit('other-unit-control', '--drive=50.1,20.1,50,90 --motion 0,0,0 --exit-after 4')
    bad += unlike('functions called on a 3.2', len(set(ln for ln in log.splitlines() if ln.startswith(asked))), 30)
    log, more, _ = app.unit('other-unit', '--unit 3.0 --drive=50.1,20.1,50,90 --motion 0,0,0 --exit-after 4')
    return bad + more + [ln for ln in log.splitlines() if ln.startswith(asked)] + lacks(log, 'main.qml gets liveSays Not asked: this is not an IHU 3.2')


def mark():
    """a mark's line has the raw values of that moment, not those of the last question, and is on the stick at once; all that was shut is the baseline"""
    now = {'live': '0200000001010201010000000000000000000000000000006200000022000000fa000000e4020000', 'more': '0101010101010101010100000000', 'settings': '676967ff5b00000061000000'}
    then = ' '.join(f'--then 3.5,{what},{raw}' for what, raw in now.items())
    log, bad, root = app.unit('mark', f'--signal 2,allShut {then} --signal 3.5,marked,Door --signal 4,marked,Other --exit-after 6')
    stick = next(iter((root / 'UH1').glob('Glance.log')), None)
    lines = [ln for ln in (stick.read_text() if stick else '').splitlines() if '[mark]' in ln]
    want = r'\[\d+\] \[mark\] 1 Door at \d\d:\d\d:\d\d UTC: live 0:2 4:1 5:1 2 1 1 9:0 0 0 12:0 0 0 24:98 34 250 740; more 0:1 1 1 1 1 5:1 1 1 1 9:1 10:0 0 0 0; settings tyres 103 105 103 255 fuel 91 97'
    if len(lines) != 2 or not re.fullmatch(want, lines[0]) or '[mark] 2 Other at ' not in lines[1]: bad.append(f'the marks on the stick are {lines}')
    if not re.search(r'main\.qml gets markSays Mark 1: Door, \d\d:\d\d:\d\d UTC', log): bad.append('the page is not told of the mark')
    shut = app.data('mark') / 'shut'
    bad += unlike('data/shut', shut.exists() and shut.read_bytes(), bytes([2, 1, 1, 1, 1, 1, 1, 1, 1, 1]))
    bad += unlike('fuel now and on average', [gets(log, 'fuelNow'), gets(log, 'fuelAverage')], [['-1', '90', '91'], ['-1', '97']]) + unlike('the hour, and the lamps in the dark', [gets(log, 'hour'), gets(log, 'lamps')], [['', 'day', 'night'], ['-1', '1']])
    order = [t for t in re.findall(r'main\.qml gets (parts\w+ \d+)', log)]
    told = [t for i, t in enumerate(order) if t not in order[:i]]
    return bad + unlike('the parts on the page', told, ['partsState 0', 'partsOpen 0', 'partsState 1', 'partsState 2', 'partsOpen 1'])


def touches():
    """what can go wrong unnoticed: a touch that came is not in the log, so it reads as one that the unit kept; one that the unit took back reads as a tap;
    taps on the tile use up the lines of the full screen; the lines end without a word, which reads as no more touches"""
    log, bad, _ = app.unit('touch', '--state 0.3,3 --event 1,194 --event 1.1,195 --event 1.2,196 --signal 1.3,felt,fullScreen --state 2,4 --event 3,2 --event 3.1,5 --event 3.2,3 --event 3.3,4 --event 3.4,194 --event 3.5,209 --signal 3.6,felt,openSheet --state 4.5,2 --event 5.5,2 --exit-after 6.5')
    bad += unlike('the touches', lines_with(log, '[touch]'), ['open tile: touch begins', 'open tile: touch ends', 'open tile, the page: fullScreen', 'full screen: mouse down', 'full screen: mouse up', 'full screen: mouse down twice',
                                                               'full screen: touch begins', 'full screen: touch taken back', 'full screen, the page: openSheet', 'hidden: mouse down'])
    many = ' '.join(f'--event {1 + i / 100:.2f},194' for i in range(103))
    log, more, _ = app.unit('touch-many', f'--state 0.3,3 {many} --state 3,4 --event 4,194 --exit-after 5')
    said = lines_with(log, '[touch]')
    return bad + more + unlike('103 touches on the tile and one on the full screen', (len(said), set(said[:100]), said[100:]), (102, {'open tile: touch begins'}, ['open tile: no more lines of this kind in this run', 'full screen: touch begins']))


def shut():
    """ten zeros where the doors should be are no doors: the page shows them neither as shut nor as open, and they do not become the baseline.
    A baseline that the app said it kept is there in the next run, whatever file was in its place before"""
    real = bytes([2, 1, 1, 1, 1, 1, 1, 1, 1, 1])
    told = lambda log: sorted(set(re.findall(r'main\.qml gets (parts\w+ \d+)', log)))
    def baseline(root): (app.data(root.parent.name) / 'shut').write_bytes(real)
    log, bad, _ = app.unit('shut-zeros', f'--raw-more {"00" * 14} --signal 2,allShut --exit-after 4', baseline)
    bad += unlike('the parts on the page', told(log), ['partsOpen 0', 'partsState 0']) + unlike('data/shut', (app.data('shut-zeros') / 'shut').read_bytes(), real)
    bad += lacks(log, '[more] 0:0 0 0 0 0 5:0 0 0 0 9:0 10:0 0 0 0', 'main.qml gets shutSays Not kept: the car does not give the doors')
    (app.data('shut-long') / 'shut').parent.mkdir(parents=True)
    (app.data('shut-long') / 'shut').write_bytes(bytes([9] * 14))
    log, more, _ = app.unit('shut-long', '--signal 2,allShut --exit-after 4')
    bad += more + ['it does not say Kept'] * (not re.search(r'main\.qml gets shutSays Kept at \d\d:\d\d:\d\d UTC', log)) + unlike('data/shut', (app.data('shut-long') / 'shut').read_bytes(), real)
    log, more, _ = app.unit('shut-long', '--exit-after 4')
    bad += more + unlike('the parts on the page of the next run', told(log), ['partsOpen 0', 'partsState 0', 'partsState 2'])
    # over a baseline that is there a new one needs no room: a disk that has become full takes it, and loses neither
    def older(root): (app.data(root.parent.name) / 'shut').write_bytes(bytes([1] * 10))
    log, more, _ = app.unit('shut-full', '--full-at 1 --signal 2,allShut --exit-after 4', older)
    return bad + more + ['on a full disk it does not say Kept'] * (not re.search(r'main\.qml gets shutSays Kept at \d\d:\d\d:\d\d UTC', log)) + unlike('data/shut on a full disk', (app.data('shut-full') / 'shut').read_bytes(), real)


CODES = 'vehicleType', 'engineCode', 'propulsionCode', 'gearboxCode', 'unitCode', 'audioCode', 'steeringCode', 'instrumentCode', 'hudCode', 'telematicsCode'      # as in --codes of car_sim.py


def profile():
    """the car's codes and its model year are on the page, each as itself, and what the unit does not have or does not know yet is not; the choices are kept, and the log says when they are not"""
    name = 'profile'
    log, bad, disk = app.unit(name, '--signal 2,wantsProfile,1,2 --signal 3,marked,Door --signal 4,allShut --exit-after 6')
    bad += unlike('the codes', [gets(log, c)[-1] for c in CODES], ['42', '23', '3', '5', '4', '7', '1', '2', '0', '255'])
    bad += lacks(log, 'main.qml gets modelYear 2020', 'main.qml gets profileSays Works')
    bad += unlike('one configuration read per field', log.count('sim: configuration read '), 10)
    for token in ('TESTONLY', 'L1234567'):
        if token in log or any(token.encode(encoding) in f.read_bytes() for f in disk.rglob('*') if f.is_file()
                               for encoding in ('ascii', 'utf-16le')):
            bad.append('VIN in log, page or files')
    bad += unlike('manual choices', (app.data(name) / 'profile').read_bytes(), bytes([1, 2]))
    log, more, _ = app.unit(name, '--lacks Engine,VINCurrent --exit-after 4')
    bad += more + lacks(log, 'main.qml gets modelIndex 1', 'main.qml gets trimIndex 2', 'main.qml gets vehicleType 42',
                        'main.qml gets profileSays Partial reading')
    if 'main.qml gets modelYear 2020' in log or 'main.qml gets engineCode 23' in log: bad.append('invented partial profile')
    log, more, _ = app.unit('profile-late', '--profile-late 2 --exit-after 8')
    bad += more + unlike('what the unit knows later', [gets(log, w) for w in ('instrumentCode', 'modelYear', 'profileSays')], [['-1', '2'], ['-1', '2020'], ['Not asked yet', 'Partial reading', 'Works']])
    log, more, _ = app.unit('profile-never', '--profile-late 100 --exit-after 10')
    bad += more + unlike('what the unit never knows', [gets(log, w) for w in ('instrumentCode', 'modelYear', 'profileSays')], [['-1'], ['-1'], ['Not asked yet', 'Partial reading']])
    bad += unlike('the questions: each code once, and the one that is missing three times more', log.count('sim: configuration read '), 13)
    log, more, _ = app.unit('profile-empty', '--lacks VehicleType,Engine,PropulsionType,Gearbox,IHULevel,RadioAmpAndSpeakerSystem,SteeringWheelPosition,HeadUpDisplay,TelematicModule --profile-late 2 --exit-after 8')
    bad += more + unlike('what comes after a first answer with nothing in it', [gets(log, w) for w in ('instrumentCode', 'modelYear', 'vehicleType')], [['-1', '2'], ['-1', '2020'], ['-1']])
    log, more, _ = app.unit('profile-full', '--full-at 1 --signal 2,wantsProfile,1,2 --exit-after 4')
    bad += more + unlike('a choice on a full disk', [gets(log, w) for w in ('profileSaved', 'modelIndex', 'trimIndex')], [['0'], ['1'], ['2']]) + app.has('profile-full', '[profile] The choice is not kept: error 112')
    log, more, _ = app.unit('profile-ended', '--ends profile --exit-after 5')
    bad += more + unlike('profile mark after interruption', marks('profile-ended'), ['asking-profile'])
    log, more, _ = app.unit('profile-ended', '--exit-after 5')
    return bad + more + lacks(log, '[profile] Left out', '[settings] Works') + unlike('skipped profile', log.count('sim: configuration read '), 0)


def look():
    """the look that was chosen is there in the next run, a short word after a long one and on a full disk too; what is none of the four words is comfort"""
    def kept(name, before, args):
        """one run with that file on the disk -> the looks that the page is told, and the file after it"""
        def put(root):
            if before is not None: (app.data(name) / 'look').write_bytes(before)
        log, more, _ = app.unit(name, f'{args} --exit-after 4', put)
        f = app.data(name) / 'look'
        return gets(log, 'mode'), f.exists() and f.read_bytes().rstrip(bytes(1)), more
    bad = []
    for name, before, args, want in (('look', None, '--signal 2,wantsLook,offroad', (['comfort', 'offroad'], b'offroad')), ('look', None, '--signal 2,wantsLook,eco', (['offroad', 'eco'], b'eco')),
                                     ('look', None, '--signal 2,wantsLook,Sport', (['eco', 'comfort'], b'comfort')), ('look-full', b'dynamic\0', '--full-at 1 --signal 2,wantsLook,eco', (['dynamic', 'eco'], b'eco')),
                                     ('look-none', None, '--full-at 1 --signal 2,wantsLook,eco', (['comfort', 'eco'], b'')), ('look-other', b'ecoroad', '', (['comfort'], b'ecoroad')),
                                     ('look-long', b'eco' * 100, '', (['comfort'], b'eco' * 100)), ('look-hand', b'eco', '', (['eco'], b'eco'))):
        *got, more = kept(name, before, args)
        bad += more + unlike(f'{name} {args}', tuple(got), want)
    return bad + app.has('look-none', '[look] eco is not kept: error 112')


def paint():
    """the car's colour that was chosen is there in the next run and on a full disk too; a number that is no colour changes nothing, and a file that has none is white"""
    def kept(name, before, args):
        def put(root):
            if before is not None: (app.data(name) / 'paint').write_bytes(before)
        log, more, _ = app.unit(name, f'{args} --exit-after 4', put)
        f = app.data(name) / 'paint'
        return gets(log, 'paintIndex'), f.exists() and f.read_bytes(), more
    bad = []
    for name, before, args, want in (('paint', None, '--signal 2,wantsPaint,3', (['0', '3'], b'\3')), ('paint', None, '--signal 2,wantsPaint,4', (['3'], b'\3')), ('paint', None, '--signal 2,wantsPaint,0', (['3', '0'], b'\0')),
                                     ('paint-full', b'\1', '--full-at 1 --signal 2,wantsPaint,3', (['1', '3'], b'\3')), ('paint-none', None, '--full-at 1 --signal 2,wantsPaint,2', (['0', '2'], b'')),
                                     ('paint-other', b'\4', '', (['0'], b'\4')), ('paint-long', b'\1\1', '', (['0'], b'\1\1'))):
        *got, more = kept(name, before, args)
        bad += more + unlike(f'{name} {args}', tuple(got), want)
    return bad + app.has('paint-none', '[paint] 2 is not kept: error 112')


WEATHER = 'weather', 'outside', 'hour'                          # what the page gets of it


DRIVES = '--drive=50.1,20.1,50,90'                              # the position comes after a second: from then on the ladder of the scenery may begin


def order(log, *texts):
    """each of them is in the log, after the one before"""
    at = 0
    for t in texts:
        i = log.find(t, at)
        if i < 0: return [f'no {t!r} in the log' + ', or not in its place' * (t in log)]
        at = i + len(t)
    return []


def seconds(log, text):
    """when the app wrote a line with this text, by the simulator's clock; -1: never"""
    m = re.search(rf'^ *(\d+\.\d+) .*{re.escape(text)}', log, re.M)
    return float(m[1]) if m else -1


def scenery():
    """each step of the scenery stands under a mark until the page has had it on the screen for 10 s. The pictures wait for the first answers of the car.
    Two runs in a row that end under a mark leave that step out of the next: one may be the car that was switched off. A run that ends while the tile is hidden, or is closed, is none"""
    shown = '--state 0.3,3'
    def stands():
        log, bad, _ = app.unit('scenery', f'{DRIVES} {shown} --exit-after 14')
        bad += order(log, '[position] It comes', 'sim: a mark is put: asking-pictures', 'main.qml gets scenery 1', '[scenery] The pictures: 10 s on the screen, ', 'main.qml gets scenery 2')
        stood = seconds(log, '[scenery] The pictures: 10 s on') - seconds(log, '[scenery] Up to step 1: memory in use 50 % of 1024 MB')
        bad += [f'the pictures stood after {stood:.1f} s'] * (not 9.7 < stood < 11.5) + unlike('the marks', scenery_marks('scenery'), [])
        return bad

    def slow():
        # the page needs 8 s to load them: they have stood for some 4 s when the run ends
        log, more, _ = app.unit('scenery-slow', f'{DRIVES} {shown} --loads 8 --exit-after 14')
        return more + unlike('the scenery while it loads', gets(log, 'scenery'), ['1']) + unlike('the marks', scenery_marks('scenery-slow'), ['asking-pictures'])

    def ended():
        # ends while they are shown, and before 10 s
        log, more, _ = app.unit('scenery-ended', f'{DRIVES} {shown} --exit-after 6')
        bad = more + unlike('the scenery', gets(log, 'scenery'), ['1']) + unlike('the marks after that end', scenery_marks('scenery-ended'), ['asking-pictures'])
        log, more, _ = app.unit('scenery-ended', f'{DRIVES} {shown} --exit-after 6')
        bad += more + unlike('the scenery after one end', gets(log, 'scenery'), ['1'])
        for _ in range(2):
            log, more, _ = app.unit('scenery-ended', f'{DRIVES} {shown} --exit-after 4')
            bad += more + unlike('the scenery after two ends', gets(log, 'scenery'), []) + lacks(log, '[scenery] The pictures: left out, two runs ended within the first 10 s of it on the screen')
        (app.data('scenery-ended') / 'asking-pictures').write_bytes(b'0.0.9')
        log, more, _ = app.unit('scenery-ended', f'{DRIVES} {shown} --close-at 4')
        return bad + more + unlike('the scenery after an update', gets(log, 'scenery'), ['1']) + unlike('the marks of an app that was closed', scenery_marks('scenery-ended'), [])

    def hidden():
        # hidden after some 3 s: the page gives all of it back, no mark stands, and the time that it is hidden is not counted
        log, more, _ = app.unit('scenery-hidden', f'{DRIVES} {shown} --state 5,2 --exit-after 20')
        bad = more + unlike('the scenery of a page that is hidden', gets(log, 'scenery'), ['1', '0']) + unlike('its width', gets(log, 'placeWidth'), ['748', '0']) + unlike('its marks', scenery_marks('scenery-hidden'), [])
        log, more, _ = app.unit('scenery-hidden', f'{DRIVES} {shown} --state 6,2 --state 8,3 --exit-after 17')
        return bad + more + unlike('the scenery of a page that comes back', gets(log, 'scenery'), ['1', '0', '1', '2']) + unlike('its width', gets(log, 'placeWidth'), ['748', '0', '748'])

    return side_by_side(stands, slow, ended, hidden)


def scenery_memory():
    """no step up from 70 % of the memory in use, a step back from 85 %, and none up again in the minute after that. A second step
    back comes only when the first has had three seconds to free what it can"""
    def steps():
        log, bad, _ = app.unit('scenery-memory', f'{DRIVES} --state 0.3,3 --memory 0,70 --memory 4,69 --memory 7,84 --memory 17,69 --memory 20,85 --memory 22,50 --memory 81,84 --memory 85,85 --exit-after 93')
        told = [(float(t), n) for t, n in re.findall(r'^ *(\d+\.\d+) \[scenery\] (?:Up to|Back to) step (\d)', log, re.M)]
        bad += unlike('the steps', [n for _, n in told], ['1', '2', '1', '2', '1', '0'])
        if len(told) == 6: bad += [f'step {n} came at {t} s, not from {a} to {b}' for (t, n), (a, b) in zip(told, ((4, 5), (17, 18), (20, 21), (80, 81), (85, 86), (88, 89.5))) if not a <= t <= b]
        return bad + lacks(log, '[scenery] Step 1 waits: memory in use 70 % of 1024 MB', '[scenery] Back to step 1: memory in use 85 % of 1024 MB') + unlike('the scenery', gets(log, 'scenery'), ['1', '2', '1', '2', '1', '0'])

    def back():
        # the pictures go back before they have stood: they are on trial no more
        log, more, _ = app.unit('scenery-back', f'{DRIVES} --state 0.3,3 --memory 0,50 --memory 5,85 --exit-after 9')
        return more + unlike('the scenery', gets(log, 'scenery'), ['1', '0']) + unlike('the marks after a step back', scenery_marks('scenery-back'), [])

    def full_disk():
        log, more, _ = app.unit('scenery-full-disk', f'{DRIVES} --state 0.3,3 --full-at 1 --exit-after 5')      # not from the start: without its own mark there is no provider either, and nothing to try
        return more + unlike('the scenery on a disk that takes no mark', gets(log, 'scenery'), []) + unlike('the marks that were tried', lines_with(log, 'sim: a mark is put: ').count('asking-pictures'), 1)

    return side_by_side(steps, back, full_disk)


ROLLS = f'{DRIVES} --state 0.3,3'                               # the page may ask for a road some 12 s after the start
BEHIND = f'{DRIVES} --state 0.1,2'                              # the app runs, and its tile is not on the screen


def scenery_road():
    """the page gets the name of the road that it wants, on trial until that has been on the screen for 10 s. One that it no longer wants is no longer on trial. When the hour or the weather in the
    name changes tells the position by the sun, so that change leaves no line. Two runs that end under the road's mark leave the road out, not the pictures"""
    left_out = '[scenery] The moving road: left out, two runs ended within the first 10 s of it on the screen'

    def stands():
        log, bad, _ = app.unit('road', f'{ROLLS} --frames 10 --signal 13,wantsRoad,comfort-day --signal 25,wantsRoad,comfort-dusk --exit-after 28', packs=('', 'comfort-day', 'comfort-dusk'))
        bad += order(log, 'main.qml gets scenery 2', 'sim: a mark is put: asking-road', 'main.qml gets roadThere comfort-day\n', '[scenery] The moving road: 10 s on the screen, ')
        rate = re.findall(r'\[scenery\] (\d+) frames a second while the road moves', log)
        bad += unlike('the roads', gets(log, 'roadThere'), ['comfort-day', '', 'comfort-dusk']) + unlike('the marks', scenery_marks('road'), []) + ([] if len(rate) == 1 and 8 <= int(rate[0]) <= 11 else [f'frames a second: {rate}, not 10'])
        return bad + unlike('what is said of the roads', lines_with(log, '[scenery] The page has '), ['comfort: memory in use 50 % of 1024 MB'])

    def parked():
        long = 'comfort-' * 5
        log, more, _ = app.unit('road-parked', f'{ROLLS} --signal 12.4,wantsRoad,..\\comfort --signal 12.6,wantsRoad,Comfort-day --signal 12.8,wantsRoad,{long} --signal 13,wantsRoad,comfort-day --signal 16,wantsRoad, --exit-after 18', packs=('', 'comfort-day'))
        bad = more + unlike('the roads of a car that stops', gets(log, 'roadThere'), ['comfort-day', '']) + unlike('its marks', scenery_marks('road-parked'), [])
        return bad + unlike('names that are none', log.count('[scenery] The page wants a road that has no road\'s name'), 3)

    def memory():
        log, more, _ = app.unit('road-memory', f'{ROLLS} --memory 12.5,70 --memory 16,69 --signal 13,wantsRoad,comfort-day --exit-after 18', packs=('', 'comfort-day'))
        at = seconds(log, '[scenery] The page has comfort: memory in use 69 %')
        return more + [f'with 70 % of the memory in use the road came at {at} s, not after 16'] * (not 16 <= at <= 17)

    def ended(name, second, last):
        """the app ends within the first 10 s of the road on the screen, in run after run: that counts, whatever the second run does before. The page gets another road, or the same one again"""
        bad = []
        for wishes, road, twice in ('--signal 14.5,wantsRoad,comfort-day', 'comfort-day', False), (second, last, True):
            log, more, _ = app.unit(name, f'{ROLLS} {wishes} --exit-after 20', packs=('', 'comfort-day', 'eco-day'))
            mark = app.data(name) / 'asking-road'
            bad += more + unlike(f'{name}, the road on the page', gets(log, 'roadThere')[-1:], [road])
            bad += unlike(f'{name}, the marks, and whether two runs in a row ended so', (scenery_marks(name), mark.exists() and mark.read_bytes().endswith(b'+')), (['asking-road'], twice))
        log, more, _ = app.unit(name, f'{ROLLS} {second} --exit-after 16')
        return bad + more + lacks(log, left_out) + unlike(f'{name}, after two ends', (gets(log, 'scenery'), gets(log, 'roadThere')), (['1'], []))

    return side_by_side(stands, parked, memory, lambda: ended('road-ended-change', '--signal 14.5,wantsRoad,comfort-day --signal 16,wantsRoad,eco-day', 'eco-day'),
                        lambda: ended('road-ended-back', '--signal 14.5,wantsRoad,comfort-day --state 15.5,2 --state 16.5,3', 'comfort-day'))


def leftovers():
    """a version up to 2026.12.5 left the roads that it had unpacked in data\\road, and the mark of that. Both go at the start, also when no pack is missing or Qt takes no provider, and nothing else in data\\ does.
    A file that the disk does not give up now goes at the next start"""
    def with_them(root):
        data = app.data(root.parent.name)
        fill(data / 'road', {n: b'BM' + bytes(100) for n in ('comfort-day-as0.bmp', 'eco-dusk-b.bmp', 'part')})
        fill(data, {'asking-unpack': VERSION, 'look': b'eco\0\0\0\0\0', 'shut': bytes([1] * 10)})
    left = lambda name: sorted(n for f in app.data(name).rglob('*') if (n := f.relative_to(app.data(name)).as_posix()) in ('look', 'shut', 'asking-unpack') or n.startswith('road'))
    bad = []
    for name, more_args, packs in ('leftovers', '', ALL_PACKS), ('leftovers-without', f'--qt-lacks {next(iter(provider_sim.QT))}', ()):
        log, more, _ = app.unit(name, f'--exit-after 3 {more_args}', with_them, packs=packs)
        bad += more + unlike(f'{name}: what is left', left(name), ['look', 'shut']) + unlike(f'{name}: what the log says', lines_with(log, '[road]'), ['data\\road is gone, with 3 files'])
        bad += unlike(f'{name}: the packs', len([*(app.data(name) / 'pictures').glob('*.pack')]), len(LIST['packs']) if packs else 0)
    held = app.data('leftovers-held') / 'road/eco-dusk-b.bmp'
    def one_held(root): with_them(root); held.chmod(0o444)
    log, more, _ = app.unit('leftovers-held', '--exit-after 3', one_held)
    bad += more + unlike('what is left with a file that is held', left('leftovers-held'), ['look', 'road', 'road/eco-dusk-b.bmp', 'shut']) + unlike('what the log says of it', lines_with(log, '[road]'), ['data\\road does not go yet: error 145, after 2 files'])
    held.chmod(0o644)
    log, more, _ = app.unit('leftovers-held', '--exit-after 3')
    return bad + more + unlike('what is left after the next start', left('leftovers-held'), ['look', 'shut'])


def drawn(wide, high, clear):
    """a picture whose red, green, blue and alpha each go another way"""
    from PIL import Image
    points = [(255 * x // wide, 255 * y // high, 200 - 150 * x // wide, 255 * (x + y) // (wide + high) if clear else 255) for y in range(high) for x in range(wide)]
    im = Image.new('RGBA', (wide, high))
    im.putdata(points)
    return im if clear else im.convert('RGB')


PACKS = [('', {'img/quokka': (129, 97, False), 'img/axolotl': (90, 59, True)}), ('comfort-dusk', {'run/comfort-dusk-a': (40, 30, False)}), ('', {'sky/capybara': (44, 30, False)})]


def picture_app(name, contents=PACKS):
    """the app with a list of pictures of its own, for the list is compiled in: a copy of this tree is built further, so only the list and what reads it are another
    -> (the app, [the name and the bytes of each of these packs], {the name of a picture: its WebP}, what is wrong)"""
    tree, pkg = app.out / f'{name}-tree', app.out / f'{name}-package'
    left_out = {HERE.parent: ['.git', 'kit', 'qml', 'pictures', 'dist'], HERE.parent / 'build': ['pkg', 'test']}
    shutil.copytree(HERE.parent, tree, ignore=lambda folder, _: left_out.get(Path(folder), []))
    packs, pictures, webp = [], [], {}
    for road, inside in contents:
        pack = b''
        for picture, (wide, high, clear) in inside.items():
            out = io.BytesIO()
            drawn(wide, high, clear).save(out, 'WEBP', quality=90, method=6)
            webp[picture] = out.getvalue()
            pictures.append({'name': picture, 'pack': len(packs), 'offset': len(pack), 'bytes': len(webp[picture]), 'wide': wide, 'high': high, 'clear': clear})
            pack += webp[picture]
        packs.append((hashlib.sha256(pack).hexdigest(), pack, road))
    (tree / 'pictures').mkdir()
    (tree / 'pictures/list.json').write_text(json.dumps({'format': 1, 'packs': [{'name': h[:16], 'bytes': len(b), 'sha256': h, 'road': road} for h, b, road in packs], 'pictures': pictures}))
    p = subprocess.run(['make', '-C', str(tree), f'KIT={KIT.resolve()}', f'build/{app.exe.name}'], capture_output=True, text=True)
    shutil.copytree(app.pkg, pkg, copy_function=os.link, ignore=shutil.ignore_patterns(app.exe.name))
    if not p.returncode: shutil.copy(tree / 'build' / app.exe.name, pkg)
    shutil.rmtree(tree)
    return ihu_app.App(pkg, app.out / name), [(h[:16], b) for h, b, _ in packs], webp, [p.stdout + p.stderr] * bool(p.returncode)


def fill(folder, files):
    """these files, by their names, in a folder of the unit"""
    folder.mkdir(parents=True, exist_ok=True)
    for name, b in files.items(): (folder / name).write_bytes(b)


def broken(b): return b[:20] + bytes(12) + b[32:]               # no decoder takes a WebP file like that


def apart(a, b): return max(abs(x - y) for x, y in zip(a, b)) if len(a) == len(b) else 256


def pictures():
    """a picture comes out of its pack to Qt with the points that Pillow finds in the same WebP file, and smaller, by Qt's own rule, where the page asks for that"""
    from PIL import Image
    own, packs, webp, bad = picture_app('pictures')
    if bad: return bad
    def on_the_disk(_):
        fill(own.data('run') / 'pictures', {f'{name}.pack': b for name, b in packs})
    with AT_ONCE: log, bad, root = own.unit('run', '--picture 0.5,img/quokka --picture 1,img/axolotl --picture 1.5,img/axolotl,50,50 --exit-after 4', on_the_disk)
    # 50 of 90 points wide are less than 50 of 59 high: 59 * 50 / 90 = 32.8
    wrong = unlike('the pictures', re.findall(r'^sim: picture \d has (.*)', log, re.M), ['129 x 97 of 129 x 97, format 4', '90 x 59 of 90 x 59, format 6', '50 x 33 of 90 x 59, format 6']) + ['the mark of the provider is left'] * (own.data('run') / 'asking-provider').exists()
    if wrong: return bad + wrong
    opaque, clear, small = ((root.parent / f'picture-{n}').read_bytes() for n in range(3))
    bad += ['the opaque picture is not the one that Pillow reads'] * (opaque != Image.open(io.BytesIO(webp['img/quokka'])).convert('RGBA').tobytes('raw', 'BGRA'))
    # libwebp rounds a colour times its alpha down, Pillow to the nearest. libwebp makes a picture smaller before it turns it into red, green and blue, from colours that the file
    # has for every second point only, and Pillow after it: up to 6 apart here. Red for blue, or no alpha in the colours, is over 100 apart
    want = Image.open(io.BytesIO(webp['img/axolotl'])).convert('RGBa')
    for what, got, im, most in ('see-through', clear, want, 1), ('small', small, want.resize((50, 33), Image.Resampling.BOX), 8):
        off = apart(got, im.tobytes('raw', 'BGRa'))
        bad += [f'a point of the {what} picture is {off} from what Pillow reads, not {most} at most'] * (off > most)
    return bad


def pictures_broken():
    """a pack that is not there, one with damaged bytes, and a name that no list has. Qt gets a clear point for each, whose own size is 1 by 1 too, for the page goes by that; never a null
    picture, whose address it would write into the log. The page hears of each, the log has no name of a picture, a road or a pack, and the next picture comes"""
    own, packs, webp, bad = picture_app('pictures-broken')
    if bad: return bad
    def on_the_disk(_):
        (still, b), _, (sky, damaged) = packs
        fill(own.data('run') / 'pictures', {f'{still}.pack': b, f'{sky}.pack': broken(damaged)})
    asked = 'run/comfort-dusk-a', 'sky/capybara', 'run/comfort-dusk-a', 'img/quagga', 'img/quokka'
    with AT_ONCE: log, bad, root = own.unit('run', ' '.join(f'--picture {0.5 + 0.5 * i},{name}' for i, name in enumerate(asked)) + ' --exit-after 5', on_the_disk)
    bad += unlike('the pictures', re.findall(r'^sim: picture \d has (.*)', log, re.M), ['1 x 1 of 1 x 1, format 6'] * 4 + ['129 x 97 of 129 x 97, format 4'])
    bad += unlike('the points', [f.read_bytes() for f in sorted(root.parent.glob('picture-[0-3]'))], [bytes(4)] * 4) + unlike('what the page hears', gets(log, 'pictureFaults')[-1:], ['4'])
    bad += unlike('what the log says', lines_with(log, '[pictures] A picture '), ['cannot be read: error 2', 'cannot be decoded: error 3', 'cannot be read: error 2']) + lacks(log, '--exit-after reached')
    texts = [log, *(f.read_text() for f in root.rglob('*.log'))]
    return bad + ['there is no log to look through'] * (len(texts) < 2) + [f'{t!r} is in the log' for t in ('comfort-dusk', 'capybara', 'quagga', 'quokka', *(name for name, _ in packs)) if any(t in text for text in texts)]


# In the order of the list, but they are fetched in another: the still pictures, the road that is wanted, that of the next drive, the rest. The second still pack is larger than a TLS record
MANY_PACKS = [('comfort-dusk', {'run/comfort-dusk-a': (40, 30, False)}), ('', {'img/numbat': (129, 97, False)}), ('eco-snowday', {'run/eco-snowday-a': (44, 33, False)}), ('', {'sky/pangolin': (1500, 1100, False)}),
              ('offroad-night', {'run/offroad-night-a': (48, 36, False)})]
DUSK, STILL, SNOW, LARGE, NIGHT = range(len(MANY_PACKS))
pack_apps, pack_apps_lock = [], threading.Lock()


def pack_app():
    """the app with MANY_PACKS, built once for all parts that want it. Each run needs a name of its own"""
    with pack_apps_lock:
        if not pack_apps:
            pack_apps.append(picture_app('packs', MANY_PACKS))
            fill(SERVED, {f'{name}.pack': b for name, b in pack_apps[0][1]})
    return pack_apps[0]


SERVED = app.out / 'packs-served'                                # what the server of the pictures has
FETCHES = f'{BEHIND} --pack-files {SERVED} --packs'              # the tile is hidden, and the car says where it is, so the first request goes out after some 2 s
def fetched(log, packs):
    """the requests for packs, one after the other, as their places in MANY_PACKS"""
    return [[name for name, _ in packs].index(t) for t in lines_with(log, 'sim: a pack is asked for:')]


def packs_there(own, run, files):
    """what is in data\\pictures after that run, against these files by their names"""
    return sorted(f.name + ', other bytes' * (f.read_bytes() != files.get(f.name)) for f in (own.data(run) / 'pictures').glob('*'))


def packs():
    """a car that says where it is, and a tile that is hidden all the time: the packs do not wait for a weather that nobody asks for, and one of them opens the unit's firewall. On the screen
    the weather goes first, then come the still pictures, the road that is wanted, that of the next drive and the rest, byte for byte. The next run asks nothing. The log has no name of
    a picture, a road or a pack, and of the packs just these lines, none for a single one"""
    own, packs, webp, bad = pack_app()
    if bad: return bad
    files = {f'{name}.pack': b for name, b in packs}
    def stills(root): fill(own.data(root.parent.name) / 'pictures', {f'{packs[i][0]}.pack': packs[i][1] for i in (STILL, LARGE)})      # so the pictures are on trial once the tile is there

    def hidden():
        with AT_ONCE: log, bad, _ = own.unit('hidden', f'{FETCHES} blocked,answer --firewall open --close-at 24')
        bad += order(log, 'sim: a mark is put: asking-packs', 'sim: packs permit started (given)', "[packs] the unit's leave: given, 0", 'sim: packs lookup 1', 'sim: weather firewall open', "[packs] the unit's firewall: open for this app\n", 'sim: packs lookup 2', 'sim: weather firewall closed')
        return bad + ['the weather was asked for'] * ('sim: weather lookup' in log) + unlike('hidden: the requests', fetched(log, packs), [STILL, LARGE, DUSK, SNOW, NIGHT]) + unlike('hidden: the packs', packs_there(own, 'hidden', files), sorted(files))

    def shown():
        before = lambda _: fill(own.data('shown') / 'pictures', {f'{packs[STILL][0]}.part': b'half', '0123456789abcdef.pack': b'another'})
        with AT_ONCE: log, bad, root = own.unit('shown', f'{DRIVES} --weather answer --pack-files {SERVED} --packs answer --signal 3,wantsRoad,offroad-night --signal 3,roadAhead,eco-snowday --exit-after 32', before)
        bad += order(log, 'sim: weather lookup 1', '[weather] state 7, ', 'sim: a mark is put: asking-packs', 'sim: packs lookup 1') + unlike('shown: the requests', fetched(log, packs), [STILL, LARGE, NIGHT, SNOW, DUSK])
        bad += unlike('shown: the packs', packs_there(own, 'shown', files), sorted(files)) + ['the mark is left'] * (own.data('shown') / 'asking-packs').exists()
        said = [re.sub(r'\d+ s$', '# s', t) for t in lines_with(log, '[packs]')]
        bad += unlike('what the log says', said, ['0 of 5 packs are there', 'Asked, nothing yet', "the unit's leave: given, 0", 'The server answers', 'All still pictures are there. In this run from the network: 2 packs',
                                                  'All pictures are there. In this run from the network: 5 packs'])
        bad += unlike('what the page gets', [gets(log, n)[-1:] for n in ('picturesHave', 'picturesAll', 'packsSays')], [[str(sum(map(len, files.values())) // 1000)]] * 2 + [['All pictures are there']])
        bad += unlike('what the page gets of the still ones', [gets(log, n)[-1:] for n in ('stillsHave', 'stillsAll', 'picturesTaken')], [[str((len(packs[STILL][1]) + len(packs[LARGE][1])) // 1000)]] * 2 + [['1']])
        log, more, root = own.unit('shown', f'{FETCHES} answer --exit-after 5')
        bad += more + [ln for ln in log.splitlines() if ln.startswith('sim: ') and 'pack' in ln and 'main.qml' not in ln] + unlike('the next run', lines_with(log, '[packs]'), ['5 of 5 packs are there'])
        logs = [f.read_text() for f in root.rglob('*.log')]
        return bad + ['there are no logs to look through'] * (len(logs) < 2) + [f'{t!r} is in a log' for t in (*(name for name, _ in packs), *webp, *(road for road, _ in MANY_PACKS if road)) if any(t in text for text in logs)]

    def in_turn(scene, *events):
        # the tile comes while a pack is under way: the weather waits for that one alone, whether it ends before the weather can begin or after
        with AT_ONCE: log, bad, _ = own.unit(f'in-turn-{scene}', f'{FETCHES} {scene},answer --state 4,3 --weather answer --exit-after 32', stills)
        bad += order(log, 'sim: packs lookup 1', 'main.qml gets placeWidth 748', *events, 'sim: permit started (given)', '[weather] state 7, ', 'sim: packs lookup 2')
        return bad + unlike(f'{scene}: the packs before the weather', log.partition('sim: weather lookup 1')[0].count('sim: packs lookup'), 1)

    def after_the_trial():
        # without a weather to wait for, the first request of a run still waits until the pictures have stood, and the disk, which holds the page, is not asked for its room before that
        def before(root): stills(root); (own.data('after-the-trial') / 'asking-weather').write_bytes(VERSION + b'+')
        with AT_ONCE: log, bad, _ = own.unit('after-the-trial', f'{DRIVES} --pack-files {SERVED} --packs answer --exit-after 17', before)
        bad += unlike('how often the disk is asked for its room before the first request', log.partition('sim: a mark is put: asking-packs')[0].count('sim: the disk is asked how much of it is free'), 1)
        return bad + order(log, '[weather] Left out', 'sim: a mark is put: asking-pictures', '[scenery] The pictures: 10 s on the screen', 'sim: a mark is put: asking-packs')

    stood, ended = '[scenery] The pictures: 10 s on the screen', 'sim: packs permit returned'
    return side_by_side(hidden, shown, lambda: in_turn('slow', ended, stood), lambda: in_turn('slower', stood, ended), after_the_trial)


def scenery_packs():
    """the page gets its pictures when the last pack of still ones is there, and a road when its own is, also while it waits for it. That they are missing holds nothing else up. Without a provider nobody
    could show them, so none is fetched. A still pack that turns out damaged takes no picture back, but after a step back for memory all must be there again; the road goes with its pack"""
    own, packs, _, bad = pack_app()
    if bad: return bad
    size = lambda *numbers: str(sum(len(packs[i][1]) for i in numbers) // 1000)
    def there(*numbers, damaged=()):
        return lambda root: fill(own.data(root.parent.name) / 'pictures', {f'{packs[i][0]}.pack': broken(packs[i][1]) if i in damaged else packs[i][1] for i in numbers})
    fetches = f'{ROLLS} --pack-files {SERVED} --packs'

    def last_still():
        with AT_ONCE: log, bad, _ = own.unit('last-still', f'{fetches} slow,answer --exit-after 12', there(STILL))
        return bad + order(log, 'sim: weather lookup 1', f'sim: a pack is asked for: {packs[LARGE][0]}', f'main.qml gets picturesHave {size(STILL, LARGE)}\n', '[scenery] Up to step 1', 'main.qml gets scenery 1') + unlike('the scenery', gets(log, 'scenery'), ['1']) + unlike('what the page has of the still ones', gets(log, 'stillsHave'), [size(STILL), size(STILL, LARGE)])

    def none():
        with AT_ONCE: log, bad, _ = own.unit('no-still', f'{fetches} names --weather answer --exit-after 8', there(LARGE, DUSK, SNOW, NIGHT))
        return bad + unlike('the scenery without one still pack', gets(log, 'scenery'), []) + lacks(log, '[weather] state 7, ')

    def no_provider():
        with AT_ONCE: log, bad, _ = own.unit('no-provider', f'{fetches} answer --qt-lacks {next(iter(provider_sim.QT))} --exit-after 8', lambda root: (there(STILL, LARGE)(root), fill(root / 'UH1/Glance-pictures', {f'{name}.pack': b for name, b in packs})))
        return bad + unlike('whether the unit takes pictures', gets(log, 'picturesTaken'), ['0']) + unlike('the scenery without a provider', gets(log, 'scenery'), []) + unlike('the packs that are asked for, or come from the stick', [t for t in log.splitlines() if 'sim: packs' in t or 'sim: a pack is' in t], [])

    def awaited():
        """how long its pack took tells the size, that the road's hour, and that the position by the sun: so the log has no line when the road comes, nor one that comes a known time after it"""
        with AT_ONCE: log, bad, _ = own.unit('awaited', f'{fetches} slow --frames 10 --signal 13,wantsRoad,comfort-dusk --exit-after 32', there(STILL, LARGE, SNOW, NIGHT))
        bad += order(log, 'main.qml gets scenery 2', 'main.qml gets packsSays All pictures are there\n', 'sim: a mark is put: asking-road', 'main.qml gets roadThere comfort-dusk\n') + unlike('the marks', [f.name for f in own.data('awaited').glob('asking-*')], [])
        return bad + unlike('what is said of the road', [t for t in lines_with(log, '[scenery]') if 'step' not in t and 'pictures' not in t], [])

    def damaged():
        with AT_ONCE: log, bad, _ = own.unit('goes-back', f'{ROLLS} --picture 5,img/numbat --signal 13,wantsRoad,comfort-dusk --picture 15,run/comfort-dusk-a --memory 0,50 --memory 17,90 --memory 26,50 --exit-after 92', there(*range(len(packs)), damaged=(STILL, DUSK)))
        return bad + unlike('the scenery', gets(log, 'scenery'), ['1', '2', '1', '0']) + unlike('the roads', gets(log, 'roadThere'), ['comfort-dusk', '']) + unlike('the packs that are left', len([*(own.data('goes-back') / 'pictures').glob('*')]), len(packs) - 2)

    return side_by_side(last_still, none, no_provider, awaited, damaged)


def packs_refused():
    """whatever is not the pack of the list leaves nothing on the disk. Another status, a redirect, a head of 9 KB, other bytes or another length: that pack is not asked for again in this run, and the next one
    comes at once, but after three such in a row only in five minutes. An answer that stops: the same pack again, in five minutes. The app runs on"""
    own, packs, _, bad = pack_app()
    if bad: return bad
    def run(what, scenes, asked, left_out, *failures, later=0):
        """later: the seconds that the unit holds the program 14 s after its start"""
        name = f'refused-{what}'
        with AT_ONCE: log, bad, _ = own.unit(name, f'{FETCHES} {scenes},answer --pause 14,{later} --exit-after {later + 26}')
        bad += unlike(f'{what}: the requests', fetched(log, packs), asked) + unlike(f'{what}: the packs', packs_there(own, name, dict((f'{n}.pack', b) for n, b in packs)), sorted(f'{packs[i][0]}.pack' for i in set(asked) - set(left_out)))
        if set(asked) == set(range(len(packs))): bad += unlike(f'{what}: what the page gets at the end', gets(log, 'packsSays')[-1:], [REFUSED])
        return bad + unlike(f'{what}: what the log says', [t for t in lines_with(log, '[packs]') if t.startswith('state')], [*failures]) + lacks(log, '--exit-after reached')

    three = 'state 6, error 0, status 404', 'state 6, error 0, status 302', 'state 6, error 0, status 200'
    return side_by_side(lambda: run('three', '404,302,wrong', [STILL, LARGE, DUSK], [STILL, LARGE, DUSK], *three, later=270),
                        lambda: run('three-later', '404,302,wrong', [STILL, LARGE, DUSK, SNOW, NIGHT], [STILL, LARGE, DUSK], *three, later=310),
                        lambda: run('length', 'long,short', [STILL, LARGE, DUSK, SNOW, NIGHT], [STILL, LARGE], 'state 6, error 0, status 200', 'state 5, error 0, status 200'),
                        lambda: run('stops', 'stops', [STILL], [STILL], 'state 5, error 10060, status 200', later=270),
                        lambda: run('stops-later', 'head,stops', [STILL, LARGE, LARGE, DUSK, SNOW, NIGHT], [STILL], 'state 6, error 0, status 200', 'state 5, error 10060, status 200', later=310))


def packs_ended():
    """two runs that ended before the first byte of an answer leave the packs out of the next. Two that ended in the middle of a pack, which can take minutes, do not"""
    own, packs, _, bad = pack_app()
    if bad: return bad
    mark = lambda name: ['asking-packs'] * (own.data(name) / 'asking-packs').exists()

    def early():
        bad = []
        for _ in range(2):
            with AT_ONCE: log, more, _ = own.unit('ended-early', f'{FETCHES} answer --ends packs --exit-after 14')
            bad += more + lacks(log, 'sim: packs ends the app') + unlike('the mark of an end before the first byte', mark('ended-early'), ['asking-packs'])
        with AT_ONCE: log, more, _ = own.unit('ended-early', f'{FETCHES} answer --exit-after 8')
        return bad + more + unlike('the requests after two such ends', log.count('sim: packs lookup'), 0) + lacks(log, 'main.qml gets packsSays Left out: the app ended while asking it')

    def amid():
        bad = []
        for _ in range(2):
            with AT_ONCE: log, more, _ = own.unit('ended-amid', f'{FETCHES} half --exit-after 14')
            bad += more + lacks(log, 'sim: packs waiting') + unlike('the mark of an end in the middle of a pack', mark('ended-amid'), []) + unlike('the files of such an end', packs_there(own, 'ended-amid', {}), [f'{packs[STILL][0]}.part, other bytes'])
        with AT_ONCE: log, more, _ = own.unit('ended-amid', f'{FETCHES} answer --exit-after 10')
        return bad + more + unlike('the first request after two such ends', fetched(log, packs)[:1], [STILL])

    return side_by_side(early, amid)


def packs_damaged():
    """a pack with the right size and wrong bytes, as a power cut can leave one: its picture fails, its SHA-256 is counted again, and it goes and is fetched again, and then its picture comes.
    At the start all goes that the list does not have: half a pack, one of another version, one of another size. A pack that the disk cannot read to its end has no SHA-256 that could differ:
    it stays, and the log says so once in a run"""
    own, packs, _, bad = pack_app()
    if bad: return bad
    files = {f'{name}.pack': b for name, b in packs}
    damaged, other_size = f'{packs[STILL][0]}.pack', f'{packs[SNOW][0]}.pack'
    there = {**files, damaged: broken(files[damaged]), other_size: files[other_size] + b'.'}
    before = lambda run: fill(own.data(run) / 'pictures', {**there, f'{packs[SNOW][0]}.part': b'half', '0123456789abcdef.pack': b'another'})
    with AT_ONCE: log, bad, _ = own.unit('damaged-alone', '--picture 1,img/numbat --picture 1.5,run/comfort-dusk-a --exit-after 5', lambda _: before('damaged-alone'))
    left = {n: b for n, b in there.items() if n not in (damaged, other_size)}
    bad += unlike('the packs without a network', packs_there(own, 'damaged-alone', files), sorted(left))
    bad += unlike('what the page has of them, and of how many', [gets(log, f'pictures{n}')[-1:] for n in ('Have', 'All')], [[str(sum(map(len, b.values())) // 1000)] for b in (left, files)])
    bad += unlike('what the log says', lines_with(log, '[packs]')[:2], ['4 of 5 packs are there', 'A pack on the disk is damaged, and goes'])
    with AT_ONCE: log, more, _ = own.unit('damaged', f'{FETCHES} answer --picture 1,img/numbat --picture 14,img/numbat --exit-after 16', lambda _: before('damaged'))
    bad += more + unlike('the packs that are fetched', sorted(fetched(log, packs)), [STILL, SNOW]) + unlike('the packs with a network', packs_there(own, 'damaged', files), sorted(files))
    bad += unlike('the picture before and after', re.findall(r'^sim: picture \d has (.*)', log, re.M), ['1 x 1 of 1 x 1, format 6', '129 x 97 of 129 x 97, format 4'])
    with AT_ONCE: log, more, _ = own.unit('damaged-unread', f'--picture 1,img/numbat --picture 3,img/numbat --unread {damaged} --exit-after 5', lambda _: fill(own.data('damaged-unread') / 'pictures', files))
    bad += more + unlike('the pictures of a pack that the disk cannot read', re.findall(r'^sim: picture \d has (.*)', log, re.M), ['1 x 1 of 1 x 1, format 6'] * 2)
    bad += unlike('the packs after a read error', packs_there(own, 'damaged-unread', files), sorted(files)) + unlike('what the log says of a read error', lines_with(log, '[packs]'), ['5 of 5 packs are there', 'A pack on the disk cannot be read: error 23'])
    with AT_ONCE: log, more, _ = own.unit('damaged-gone', f'{FETCHES} answer --picture 1,img/numbat --picture 14,img/numbat --gone {damaged} --exit-after 16', lambda _: fill(own.data('damaged-gone') / 'pictures', files))
    bad += more + unlike('the packs that are fetched for one whose file is gone', fetched(log, packs), [STILL]) + unlike('the packs after that', packs_there(own, 'damaged-gone', files), sorted(files))
    bad += unlike('the picture before and after its file was gone', re.findall(r'^sim: picture \d has (.*)', log, re.M), ['1 x 1 of 1 x 1, format 6', '129 x 97 of 129 x 97, format 4'])
    return bad + unlike('what the log says of a pack whose file is gone', [t for t in lines_with(log, '[packs]') if t.startswith('A pack on the disk')], [])


def packs_stick():
    """a stick has one good pack and one that is damaged: the good one comes without a request, the damaged one from the network. A stick with all packs fills an empty folder, and the
    unit is not even asked for its leave. Without room for a pack and 100 MB beside it nothing is copied, and nothing asked for. A disk that does not say how much of it is free counts as one with room,
    or no pack would ever come: the log says that once"""
    own, packs, _, bad = pack_app()
    if bad: return bad
    files = {f'{name}.pack': b for name, b in packs}
    good, damaged = f'{packs[NIGHT][0]}.pack', f'{packs[LARGE][0]}.pack'

    def copied():
        def before(root):
            fill(own.data('stick') / 'pictures', {n: b for n, b in files.items() if n not in (good, damaged)})
            fill(root / 'UH1/Glance-pictures', {good: files[good], damaged: files[damaged][:-1] + b'.'})
        with AT_ONCE: log, bad, _ = own.unit('stick', f'{FETCHES} answer --exit-after 14', before)
        bad += unlike('the packs that are written', lines_with(log, 'sim: a pack is written:'), [packs[LARGE][0], packs[NIGHT][0], packs[LARGE][0]]) + unlike('the requests', fetched(log, packs), [LARGE])
        return bad + unlike('the packs', packs_there(own, 'stick', files), sorted(files)) + unlike('what the log says first', lines_with(log, '[packs]')[:2], ['3 of 5 packs are there', 'A file on the stick is damaged: left out in this run'])

    def whole():
        with AT_ONCE: log, bad, _ = own.unit('stick-whole', f'{FETCHES} answer --free 101 --exit-after 6', lambda root: fill(root / 'UH2/Glance-pictures', files))
        said = [re.sub(r'\d+ s$', '# s', t) for t in lines_with(log, '[packs]')]
        bad += ['the unit is asked for its leave'] * ('sim: packs permit' in log) + unlike('what the page says of a whole stick', gets(log, 'packsSays')[-1:], ['All pictures are there'])
        return bad + unlike('the packs of a whole stick', packs_there(own, 'stick-whole', files), sorted(files)) + unlike('what the log says of a whole stick', said, [
            '0 of 5 packs are there', 'All still pictures are there. In this run from a stick: 2 packs', 'All pictures are there. In this run from a stick: 5 packs'])

    def full():
        with AT_ONCE: log, bad, _ = own.unit('stick-full', f'{FETCHES} answer --free 100 --exit-after 6', lambda root: fill(root / 'UH1/Glance-pictures', files))
        bad += ['the unit is asked for its leave on a full disk'] * ('sim: packs permit' in log) + unlike('what the page says of a full disk', gets(log, 'packsSays')[-1:], ['Not asked: too little room on the disk'])
        return bad + unlike('the packs that are written on a full disk', lines_with(log, 'sim: a pack is written:'), []) + unlike('the packs on a full disk', packs_there(own, 'stick-full', files), [])

    def silent():
        with AT_ONCE: log, bad, _ = own.unit('stick-silent', f'{FETCHES} answer --free-unknown --exit-after 10', lambda root: fill(root / 'UH1/Glance-pictures', {n: b for n, b in files.items() if n != damaged}))
        bad += unlike('the packs on a disk that does not say what is free', packs_there(own, 'stick-silent', files), sorted(files)) + unlike('the requests of that run', fetched(log, packs), [LARGE])
        return bad + unlike('how often the log says it', log.count('[packs] The disk does not say how much of it is free'), 1)

    def both():
        # The network has brought one still pack and one road when the stick is put in. The stick has the other still pack and a road, and the network brings the last road after it:
        # each of the two lines has packs of both since the one before, and one size and one time for all of them, or their difference would be a single pack of one source
        on_the_stick = {f'{packs[i][0]}.pack': packs[i][1] for i in (LARGE, NIGHT)}
        with AT_ONCE: log, bad, _ = own.unit('stick-both', f'{FETCHES} answer,404,slower,answer --stick-at 5 --exit-after 28', lambda root: fill(root / 'UH1/Glance-pictures', on_the_stick))
        said = [re.sub(r'\d+ s$', '# s', t) for t in lines_with(log, '[packs]') if t.startswith('All ')]
        bad += unlike('the requests beside a stick', fetched(log, packs), [STILL, LARGE, DUSK, SNOW]) + unlike('the packs of a stick and the network', packs_there(own, 'stick-both', files), sorted(files))
        return bad + unlike('what the log says of a stick and the network', said, ['All still pictures are there. In this run from a stick and the network: 3 packs', 'All pictures are there. In this run from a stick and the network: 5 packs'])

    def no_folder():
        # the disk was full when the app began and made no folder for the packs: the folder is made when a pack is due, before the disk is asked how much of it is free, which it cannot say of a folder that is not there
        with AT_ONCE: log, bad, _ = own.unit('stick-no-folder', f'{FETCHES} answer --folder-fails pictures --exit-after 14', lambda root: fill(root / 'UH1/Glance-pictures', {good: files[good]}))
        bad += unlike('the packs that are written without a folder at first', sorted(lines_with(log, 'sim: a pack is written:')), sorted(name for name, _ in packs)) + unlike('the requests of that run', len(fetched(log, packs)), len(packs) - 1)
        return bad + unlike('the packs without a folder at first', packs_there(own, 'stick-no-folder', files), sorted(files)) + unlike('how often the log says that the disk does not tell', log.count('[packs] The disk does not say how much of it is free'), 0)

    return side_by_side(copied, whole, full, silent, both, no_folder)


def provider():
    """without one of the names that it needs of Qt there is no image provider: the log has the name, and the app runs on. One run that ends while Qt takes the provider leaves it out of the next"""
    taken = 'sim: Qt has the image provider'
    def without(n, name):
        log, bad, _ = app.unit(f'provider-without-{n}', f'--qt-lacks {name} --exit-after 3')
        return bad + lacks(log, f'[pictures] Qt has no {name}', '--exit-after reached') + [f'there is a provider without {name}'] * (taken in log)

    def ended():
        log, bad, _ = app.unit('provider-ended', '--ends provider --exit-after 3')
        bad += lacks(log, 'sim: provider ends the app') + unlike('the mark of that end', marks('provider-ended'), ['asking-provider'])
        log, more, _ = app.unit('provider-ended', '--exit-after 3')
        return bad + more + lacks(log, '[pictures] No image provider: the app ended while Qt was given it', '--exit-after reached') + ['Qt is given the provider again'] * (taken in log)

    return side_by_side(ended, *(lambda n=n, name=name: without(n, name) for n, name in enumerate(provider_sim.QT)))


def lines_with(log, tag):
    """what the app wrote after the tag, without the simulator's own clock in front"""
    return [ln.split(tag, 1)[1].strip() for ln in log.splitlines() if tag in ln]


def gap():
    """the whole program was held for 60 s: one line says so. Only the window's thread was held for 5 s: another says that.
    The disk took 4 s over a write of the second thread: neither is said"""
    log, bad, _ = app.unit('gap', '--state 0.3,3 --pause 4,60 --exit-after 68')
    bad += ['a mark is left after more than 30 s'] * bool(marks('gap')) + unlike('the program was held', [t for t in lines_with(log, '[alive]') if 'after the unit started' not in t], ['The app was stopped for 60 s'])
    log, more, _ = app.unit('gap-window', '--slow 3,5 --exit-after 11')
    said = [t for t in lines_with(log, '[alive]') if 'after the unit started' not in t]
    if len(said) != 2 or said[0] != "The window's thread has been still for 3 s" or not re.fullmatch(r"The window's thread goes on, after [56] s", said[1]): more.append(f'the window was held: {said}')
    more += ['the slow answer is not in the log'] * (not re.search(r'\[(live|more)\] asking took 5\d\d\d ms', log))
    log, slow, _ = app.unit('gap-disk', '--slow-write 9,4 --exit-after 17')
    alive = lines_with(log, '[alive]')
    return bad + more + slow + unlike('said beside the lines of the state, of which the slow one is the third', ([t for t in alive if 'after the unit started' not in t], len(alive)), ([], 3))


def killed():
    """the log and the page say how the run before ended"""
    log, bad, _ = app.unit('killed', '--state 0.3,3 --state 4,2 --exit-after 13')
    bad += unlike('the first run', lines_with(log, '[before]'), ['No run before this one is known'])
    alive = lines_with(log, '[alive]')
    if not alive or not re.fullmatch(r'hidden, 61[01] s after the unit started, 20\d\d-\d\d-\d\d \d\d:\d\d:\d\d UTC', alive[-1]): return bad + [f'the first run was last alive {alive[-1:]}']
    log, more, _ = app.unit('killed', '--close-at 3')
    bad += more + unlike('after a run that was cut off', lines_with(log, '[before]'), ['The run before ended without a word: ' + alive[-1]])
    bad += lacks(log, 'main.qml gets beforeSays The run before ended without a word: ' + alive[-1])
    # two runs that were closed one after the other: the line must not be the same, or nobody sees that there was a second one
    closed = []
    for how in '--close-at 3', '--exit-after 3':
        log, more, _ = app.unit('killed', how)
        closed += lines_with(log, '[before]')
        bad += more
    good = r'The run before ended in good order: open tile, 60[34] s after the unit started, 20\d\d-\d\d-\d\d \d\d:\d\d:\d\d UTC'
    return bad + [f'after two runs that were closed: {closed}'] * (len(set(closed)) != 2 or not all(re.fullmatch(good, t) for t in closed))


def placeless(text):
    """the lines of a run without what the clock and the speed put into them, and without those that only a slow computer gets"""
    clock = r'^ *\d+\.\d{3} |^\[\d+\] |\d{4}-\d\d-\d\d|\d\d:\d\d:\d\d UTC|\d+ s after the unit started|\d+ ms$|(?<=gets speed )-?\d+|gets moon(?:Height|Direction|Tilt) -?\d+|(?<=gets heading )-?\d+|(?<=gets hour)(?: \w+)?$'
    return {re.sub(clock, '#', ln) for ln in text.splitlines() if not re.search(r'\] asking took \d+ ms$', ln)}


def private():
    """the position is nowhere, in no form, and neither is the speed, by the car or worked out from it, while that on the page is right. The same drive from another place leaves the same lines.
    So does another car: the model year by its VIN and the codes of its equipment are on the page, and nothing of either is in the log and the files"""
    lat, lon = random.uniform(35, 65) * random.choice((1, -1)), random.uniform(20, 170) * random.choice((1, -1))
    kmh, heading = random.randint(40, 130), random.uniform(0, 360)
    elsewhere = -math.copysign((abs(lat) - 20) % 30 + 35, lat), -math.copysign((abs(lon) + 55) % 150 + 20, lon)      # 15 and 75 degrees away, in the other halves of the world
    vin = lambda year: ''.join(random.choices('ABCDEFGHJKLMNPRSTUVWXYZ0123456789', k=9)) + year + ''.join(random.choices('ABCDEFGHJKLMNPRSTUVWXYZ0123456789', k=7))
    bad, lines = [], []
    for name, (lat, lon), car, year in ('private', (lat, lon), vin('L'), '2020'), ('private-elsewhere', elsewhere, vin('H'), '2017'):
        codes = random.sample(range(1, 256), 10)
        log, more, root = app.unit(name, f'--drive={lat:.7f},{lon:.7f},{kmh},{heading:.1f} --vin {car} --codes {",".join(map(str, codes))} --motion 0,{kmh},{heading:.1f} --signal 8,marked,Door --weather answer --exit-after 20')
        bad += unlike('the model year and the codes', [gets(log, w)[-1] for w in ('modelYear', *CODES)], [year, *map(str, codes)])
        pieces = [car[i:i + 5].encode(form) for i in range(len(car) - 4) for form in ('ascii', 'utf-16le')]
        for what, b in ('the output', log.encode()), *((f.name, f.read_bytes()) for f in root.rglob('*') if f.is_file()):
            bad += [f'{what} shows the VIN: {t}' for t in pieces if t in b] + [f'{what} has the codes'] * (bytes(codes) in b)
        bad += lacks(log, '[weather] state 7, error 0, status 200, ',      # the simulator looks at the place in the request
                     '[motion] It comes and fits the position')            # which it brings with it
        bad += more + unlike('what is said of the position', sorted(set(lines_with(log, '[position]') + lines_with(log, 'main.qml gets positionSays'))), ['Asked, nothing yet', 'It comes', 'Not asked yet'])
        speeds = [int(n) for n in re.findall(r'main\.qml gets speed (-?\d+)', log)]
        if not speeds or any(abs(n - kmh) > 2 for n in speeds): bad.append(f'the speed is {speeds}, not {kmh}')
        ways = [int(n) for n in gets(log, 'heading')]
        if not ways or any(abs((n - heading + 180) % 360 - 180) > 1 for n in ways): bad.append(f'the heading is {ways}, not {heading:.1f}')

        # the drive is shorter than 0.02 degrees of latitude; so near to the start, no number may be found in any usual unit
        near = [(abs(d) - w, abs(d) + w) for d, w in ((lat, 0.02), (lon, 0.02 / math.cos(math.radians(lat))))]
        inside = lambda n, scale: any(a * scale <= abs(n) <= b * scale for a, b in near)
        whole = lambda n: any(inside(n, scale) for scale in (3.6e3, 3.6e4, 3.6e5, 3.6e6, 1e4, 1e5, 1e6, 1e7))
        def betrays(text):
            found = [t for t in re.findall(r'\d+\.\d+', text) if inside(float(t), 1)] + [t for t in re.findall(r'\d+', text) if whole(int(t))]
            pairs = re.findall(r'(?=((?:[0-9a-f]{2} ?){4}))', text.lower())
            return found + [p for p in pairs if any(inside(int.from_bytes(bytes.fromhex(p), order, signed=True), 3.6e6) for order in ('little', 'big'))]
        bad += [f'the output shows the position: {t}' for t in betrays(log)]
        texts = [log]
        for f in (f for f in root.rglob('*') if f.is_file()):
            b = f.read_bytes()
            if f.suffix == '.log':
                texts.append(b.decode('ascii'))
                found = betrays(texts[-1]) + re.findall('speed|km/h|heading', texts[-1])
            else: found = [n for (n,) in struct.iter_unpack('<i', b[:len(b) // 4 * 4]) if inside(n, 3.6e6)]
            bad += [f'{f.name} shows the position: {t}' for t in found]
        if not (app.data(name) / 'alive').exists() or not list(root.rglob('Glance.log')): bad.append('there are no files to look through')
        page = '\n'.join(ln for ln in log.splitlines() if 'main.qml gets' in ln and not any(f'gets {w} ' in ln for w in ('modelYear', *CODES)))
        lines.append(set().union(*map(placeless, [page, *texts[1:]])))      # what the app wrote, without the simulator's own lines
    # a number in a form that nobody thought of is still another number from another place, or of another car
    return bad + [f'only from one of the two places: {t}' for t in sorted(lines[0] ^ lines[1])]


def position():
    """when the app is closed, nobody waits for the position and its mark is gone; when the positions stop, so does the speed"""
    log, bad, _ = app.unit('position-closed', '--close-at 3')
    bad += lacks(log, '[position] Asked, nothing yet', 'sim: nobody waits for the position') + [f'{m} is left after the app was closed' for m in marks('position-closed')]
    log, more, _ = app.unit('position-stops', '--drive=50.1,20.1,90,45 --fixes 6 --exit-after 14')
    bad += more + unlike('the speeds and headings, the last of them after the positions stopped', [gets(log, 'speed'), gets(log, 'heading')], [['90', '-1'], ['45', '-1']])
    log, more, _ = app.unit('position-slow', '--drive=50.1,20.1,4,45 --exit-after 8')
    return bad + more + unlike('the speeds and headings at 4 km/h', [gets(log, 'speed'), gets(log, 'heading')], [['4'], []])


def motion():
    """the car's own speed: it comes, and counts once it fits the position; it never comes, which leaves all as it is without it and holds nothing up; it stops; and it ends the app in its first call back.
    What a run has found of it, the next has from its first number on: that it fits, until the position contradicts it, and that it has said another number than 0, which makes its 0 count.
    Only as a yes or a no, only for the version that found it, and never without a position. The log says how its way compares with the position's, as a percentage"""
    drive, says = '--drive=50.1,20.1,50,90', lambda log: gets(log, 'motionSays')
    waits = ['Not asked yet', 'Asked, nothing yet']

    def comes_in():
        log, bad, _ = app.unit('motion', f'{drive} --motion 0,52,93 --close-at 17')
        bad += unlike('the speeds, headings and states', [gets(log, 'speed'), gets(log, 'heading'), says(log)], [['50', '52'], ['90', '93'], [*waits, 'It comes', 'It comes and fits the position']])
        return bad + lacks(log, 'sim: nobody waits for the motion') + [f'{m} is left' for m in marks('motion')]

    def never():
        log, bad, _ = app.unit('motion-never', f'{drive} --motion 0,none --state 0.3,3 --exit-after 36')
        bad += unlike('the speeds and states without it', [gets(log, 'speed'), says(log)], [['50'], [*waits, 'Asked, nothing in 30 s']]) + [f'{m} is left' for m in marks('motion-never')]
        return bad + order(log, 'main.qml gets scenery 1', 'sim: nobody waits for the motion', '[motion] Asked, nothing in 30 s')

    def stops():
        log, bad, _ = app.unit('motion-stops', f'{drive} --motion 0,52,90 --motion 17,none --exit-after 23')
        return bad + unlike('the speeds and states when it stops', [gets(log, 'speed'), says(log)], [['50', '52', '50'], [*waits, 'It comes', 'It comes and fits the position', 'Nothing of use for 3 s']])

    def ends():
        log, bad, _ = app.unit('motion-ends', f'{drive} --first-fix 2 --motion 0,52,90 --ends motion --exit-after 5')
        bad += lacks(log, 'sim: motion ends the app') + unlike('the marks', marks('motion-ends'), ['asking-motion'])      # and none of the position
        log, more, _ = app.unit('motion-ends', f'{drive} --motion 0,52,90 --ends motion --exit-after 10')
        return bad + more + ['MOTION is asked again'] * ('sim: motion ends the app' in log) + lacks(log, '[motion] Left out: the app ended while asking it') + unlike('the speed without it', gets(log, 'speed'), ['50'])

    fits, quick = 'It comes and fits the position', '--motion 0,52,93 --exit-after 6'         # too short for a number to fit in
    facts = lambda name: (f := app.data(name) / 'told').exists() and f.read_bytes()
    kept = lambda moved, fitted, version=VERSION: version.ljust(32, b'\0') + bytes([moved, fitted])
    def with_facts(*what): return lambda root: (app.data(root.parent.name) / 'told').write_bytes(kept(*what))

    def is_kept():
        log, bad, _ = app.unit('motion-kept', f'{drive} --motion 0,52,93 --close-at 17')
        bad += unlike('the states of the run that finds it', says(log), [*waits, 'It comes', fits]) + unlike('data/told', facts('motion-kept'), kept(1, 1))
        log, more, _ = app.unit('motion-kept', f'{drive} {quick}')
        bad += more + unlike('the states and the last speed of the next run', [says(log), gets(log, 'speed')[-1:]], [[*waits, fits], ['52']])
        log, more, _ = app.unit('motion-kept', f'{drive} --motion 0,31,90 --exit-after 20')      # miles now
        bad += more + unlike('the states and the last speed when the position contradicts it', [says(log), gets(log, 'speed')[-1:]], [[*waits, fits, 'It comes'], ['50']]) + unlike('data/told after that', facts('motion-kept'), kept(1, 0))
        log, more, _ = app.unit('motion-kept', f'{drive} {quick}')
        return bad + more + unlike('the states of the run after that', says(log), [*waits, 'It comes'])

    def of_another_version():
        log, bad, _ = app.unit('motion-kept-older', f'{drive} {quick}', with_facts(1, 1, b'0.0.9'))
        bad += unlike('the states after another version found that it fits', says(log), [*waits, 'It comes'])
        log, more, _ = app.unit('motion-kept-odd', f'{drive} {quick}', with_facts(7, 1))
        return bad + more + unlike('the states with a file that is not a yes or a no', says(log), [*waits, 'It comes'])

    def nowhere():
        log, bad, _ = app.unit('motion-kept-nowhere', quick, with_facts(1, 1))
        return bad + unlike('the speeds and states without a position', [gets(log, 'speed'), says(log)], [[], ['Not asked yet']]) + [ln for ln in log.splitlines() if 'the car is asked' in ln and 'CarStat' in ln]

    def stands():
        log, bad, _ = app.unit('motion-stood', f'{drive} --motion 0,52,90 --exit-after 5')
        bad += unlike('data/told after its first number', facts('motion-stood'), kept(1, 0))
        log, more, _ = app.unit('motion-stood', '--drive=50.1,20.1,8,45 --motion 0,0,45 --exit-after 8')      # it stands, and its places wander
        bad += more + unlike('the last speed and heading, and its state', [gets(log, 'speed')[-1:], [h for h in gets(log, 'heading')[-1:] if h != '-1'], says(log)], [['0'], [], [*waits, 'It comes']])
        log, more, _ = app.unit('motion-stood', f'{drive} --motion 0,0,90 --exit-after 10')                 # it says 0 and drives
        bad += more + unlike('the last speeds when it says 0 and drives', gets(log, 'speed')[-2:], ['0', '50'])
        log, more, _ = app.unit('motion-never-moved', '--drive=50.1,20.1,8,45 --motion 0,0,45 --exit-after 8')
        return bad + more + unlike('the speeds of one that has only ever said 0', gets(log, 'speed'), ['8']) + unlike('data/told of that one', facts('motion-never-moved'), False)

    def way():
        """1500 m at 90 km/h take a minute. The car says 93, which is 103 % of it, and 56 in miles, 62 %. Its numbers begin up to a second after the places that count, which takes up to 2 % off"""
        far, line = '--drive=50.1,20.1,90,90', lambda log: [re.sub(r'\d+', lambda m: '#' if 101 <= int(m[0]) <= 104 or 60 <= int(m[0]) <= 63 else m[0], t) for t in lines_with(log, '[motion] Its way')]
        log, bad, _ = app.unit('motion-way', f'{far} --motion 0,93,90 --exit-after 68')
        bad += unlike('what the log says of its way, 101 to 104 %', line(log), ["is # % of the position's"]) + unlike('data/told', facts('motion-way'), kept(1, 1))
        log, more, _ = app.unit('motion-way-miles', f'{far} --motion 0,56,90 --exit-after 68')
        bad += more + unlike('in miles, 60 to 63 %', [line(log), says(log)], [["is # % of the position's: no fit"], [*waits, 'It comes']]) + unlike('data/told in miles', facts('motion-way-miles'), kept(1, 0))
        log, more, _ = app.unit('motion-way-beside', f'{far} --motion 0,93,180 --exit-after 68')
        return bad + more + unlike('its direction 90 degrees beside', [line(log), says(log)], [["is # % of the position's, but its direction is another"], [*waits, 'It comes']])

    return side_by_side(comes_in, never, stops, ends, is_kept, of_another_version, nowhere, stands, way)


def hung():
    """a call of the car that never comes back: after 30 s the app ends itself, the stick has the reason, and the next run leaves that source out.
    Qt's thread standing still for as long with no call open is the unit's doing, and the app goes on"""
    def asked():
        log, bad, root = app.unit('hung', '--slow 0,100 --exit-after 40')
        bad = [b for b in bad if b != 'exit code 3'] + ['the app did not end itself'] * ('exit code 3' not in bad)
        stick = ''.join(f.read_text() for f in (root / 'UH1').glob('Glance.log'))
        bad += lacks(stick, '[alive] A call of the car has not come back for 30 s: the app ends') + unlike('the mark', marks('hung'), ['asking-live'])
        log, more, _ = app.unit('hung', '--exit-after 4')
        return bad + more + lacks(log, '[live] Left out: the app ended while asking it', '[more] Works')

    def closed():
        log, more, _ = app.unit('hung-end', '--close-at 3 --slow-end 100 --exit-after 45')
        return [b for b in more if b != 'exit code 3'] + ['the app that was closed did not end itself'] * ('exit code 3' not in more) + lacks(log, '[alive] A call of the car has not come back for 30 s: the app ends')

    def held():
        log, more, _ = app.unit('hung-not', '--stalls 3,35 --exit-after 42')
        said = [t for t in lines_with(log, '[alive]') if 'after the unit started' not in t]
        if len(said) != 2 or said[0] != "The window's thread has been still for 3 s" or not re.fullmatch(r"The window's thread goes on, after 3[56] s", said[1]): more.append(f'the window was held: {said}')
        return more + lacks(log, '--exit-after reached')

    return side_by_side(asked, closed, held)


def disk():
    """a disk that takes no mark: none of the car's functions is called, and each source tries its mark once and leaves nothing of it, and so does the provider of the pictures, without which they and their packs try none.
    A disk that does not delete a mark at first: the mark goes later, so that the next run asks that source again"""
    log, bad, _ = app.unit('full-disk', '--fail full --exit-after 4')
    bad += [ln for ln in log.splitlines() if ln.startswith('sim: the car is asked: ')] + [f'{m} is left' for m in marks('full-disk') + scenery_marks('full-disk')]
    bad += unlike('the marks that were tried', sorted(lines_with(log, 'sim: a mark is put: ')), ['asking-live', 'asking-more', 'asking-position', 'asking-profile', 'asking-provider', 'asking-settings'])
    bad += lacks(log, *(f'main.qml gets {s}Says Not asked: the disk takes no mark' for s in ('live', 'more', 'settings', 'position')), '[pictures] No image provider: the disk takes no mark', '--exit-after reached') + ['Qt is given the image provider'] * ('sim: Qt has the image provider' in log)
    log, more, _ = app.unit('stuck-marks', '--drive=50.1,20.1,50,90 --marks-stay 3 --exit-after 6')
    return bad + more + lacks(log, '[live] Works', '[position] It comes') + [f'{m} is left' for m in marks('stuck-marks')]


def weather():
    """the weather is asked for once the pictures have stood, under a mark, with the unit's leave, which is given back. The page has it, and the hour by the sun"""
    log, bad, _ = app.unit('weather', f'{DRIVES} --weather answer --exit-after 18')
    bad += order(log, '[scenery] The pictures: 10 s on the screen', 'sim: a mark is put: asking-weather', 'sim: permit started (given)', "[weather] the unit's leave: given, 0", 'sim: weather lookup 1',
                 '[weather] state 7, error 0, status 200, ', 'sim: permit returned', 'main.qml gets weatherSays Data by Open-Meteo.com, CC BY 4.0')
    return bad + unlike('the weather', [gets(log, n) for n in WEATHER], [['', 'snow'], ['-100', '-3'], ['', 'day', 'night', 'dusk']]) + unlike('the marks', marks('weather'), []) \
        + unlike('the moon at the start of 2027', [gets(log, f'moon{n}') for n in ('Height', 'Direction', 'Phase', 'Tilt')], [['-1000', '-6'], ['-1000', '106'], ['-1000', '284'], ['-1000', '-39']])      # by the same method in another program


def weather_none():
    """whatever keeps the weather away is said, the page has none of it, and neither the mark nor the unit's leave stays. No leave is no reason not to try"""
    def kept_away(scene, permit, leave, says):
        name = f'weather-{scene.split()[0]}'
        log, more, _ = app.unit(name, f'{DRIVES} --weather {scene} --permit {permit} --exit-after 19')
        return more + order(log, f"[weather] the unit's leave: {leave}\n", f'main.qml gets weatherSays {says}\n') + unlike(f'{scene}: the weather', [gets(log, n) for n in WEATHER], [[''], ['-100'], ['', 'day', 'night']]) + unlike(f'{scene}: the marks', marks(name), [])

    scenes = (('blocked --firewall missing', 'refused', 'refused, 5', 'Blocked by the unit, error 10013'), ('wrong-name', 'silent', 'no word in 2 s, 1', 'No safe connection, error 56'),
              ('expired', 'busy', 'another app is asking, 0', 'No safe connection, error 54'), ('untrusted', 'missing', 'cannot be asked for, 127', 'No safe connection, error 62'),
              ('429', 'given', 'given, 0', 'Refused, status 429'))

    def closed():
        log, more, _ = app.unit('weather-closed', f'{DRIVES} --weather silent --close-at 15')
        return more + lacks(log, 'sim: weather waiting', 'sim: permit returned', 'sim: weather closed') + unlike('the marks of an app that is closed while it asks', marks('weather-closed'), [])

    def hidden():
        # hidden before the unit has said whether it lets the request out: nothing goes out until the page is on the screen again
        log, more, _ = app.unit('weather-hidden', f'{DRIVES} --state 0.3,3 --weather answer --permit silent --state 13.2,2 --state 18,3 --exit-after 23')
        return more + order(log, 'sim: a mark is put: asking-weather', 'main.qml gets placeWidth 0', 'main.qml gets weatherSays Not asked: the page was shut\n', 'main.qml gets placeWidth 748', 'sim: weather lookup 1', '[weather] state 7, ') + unlike('the marks of a page that was hidden', marks('weather-hidden'), [])

    def withdrawn(name, back):
        # hidden while the lookup is under way, some 12 to 18 s after the start: that request never reaches the server, and the log makes no fault of it. Back on the screen, the weather is asked for again,
        # at once when that lookup has ended, and else as soon as it has: not five minutes later
        log, more, _ = app.unit(name, f'{DRIVES} --state 0.3,3 --weather slow-name --state 15,2 --state {back},3 --exit-after {back + 12}')
        more += order(log, 'sim: weather lookup 1', 'main.qml gets placeWidth 0', 'main.qml gets weatherSays Not asked: the page was shut\n', 'main.qml gets placeWidth 748', 'sim: weather lookup 2', 'sim: the weather is asked for', '[weather] state 7, ')
        more += unlike(f'{name}: the requests that reached the server', log.count('sim: the weather is asked for'), 1) + unlike(f'{name}: what the log says of the requests', [t.rsplit(',', 1)[0] for t in lines_with(log, '[weather] state ')], ['7, error 0, status 200'])
        return more + unlike(f'{name}: what the page hears of a lookup that has not ended', log.count('Not asked: the lookup before it has not ended'), 0) + unlike(f'{name}: the marks', marks(name), [])

    def withdrawn_first(name, how):
        # hidden or closed while the lookup is under way, and the disk takes longer over data\alive at that moment than the lookup does: the request is withdrawn before anything is written
        log, more, _ = app.unit(name, f'{DRIVES} --state 0.3,3 --weather slow-name --slow-write 12,8 {how}')
        return more + order(log, 'sim: weather lookup 1', 'sim: permit returned') + unlike(f'{name}: the requests that reached the server', log.count('sim: the weather is asked for'), 0) + unlike(f'{name}: the marks', marks(name), [])

    def nowhere():
        log, more, _ = app.unit('weather-nowhere', '--weather answer --exit-after 15')
        return more + unlike('lookups without a position', log.count('sim: weather lookup'), 0) + lacks(log, 'main.qml gets weatherSays Not asked yet')

    return side_by_side(*(lambda s=s: kept_away(*s) for s in scenes), closed, hidden, lambda: withdrawn('weather-withdrawn', 22), lambda: withdrawn('weather-withdrawn-soon', 16.5),
                        lambda: withdrawn_first('weather-withdrawn-hidden', '--state 15,2 --exit-after 27'), lambda: withdrawn_first('weather-withdrawn-closed', '--close-at 15'), nowhere)


def weather_firewall():
    """a refused connection opens the unit's firewall for this app, once in a run, and the weather is asked for again. The rule goes when the app is closed. The simulator checks the rule itself.
    So does a connection that is refused a moment later, and a refused lookup. Bytes that the unit refuses on a connection that stands are no reason: without a scene every call of the firewall is a problem"""
    def opened(scene='blocked', name='weather-firewall'):
        log, bad, _ = app.unit(name, f'{DRIVES} --weather {scene} --firewall open --close-at 24')
        return bad + order(log, 'sim: a mark is put: asking-weather', "[weather] the unit's leave: given, 0", 'sim: weather lookup 1', 'sim: weather firewall open', "[weather] the unit's firewall: open for this app\n", 'sim: weather lookup 2',
                     '[weather] state 7, error 0, status 200, ', 'sim: permit returned', 'main.qml gets weatherSays Data by Open-Meteo.com, CC BY 4.0', 'sim: weather firewall closed') + unlike(f'{scene}: the marks', marks(name), [])

    def sent():
        log, more, _ = app.unit('weather-firewall-send', f'{DRIVES} --weather blocked-send --close-at 24')
        return more + lacks(log, 'main.qml gets weatherSays No safe connection, error 10013\n') + unlike('the lookups after a refused send', log.count('sim: weather lookup'), 1) + unlike('how often the firewall was asked after a refused send', log.count("[weather] the unit's firewall: "), 0)

    def scene_says(scene, says, lookups):
        name = f'weather-firewall-{scene}'
        log, more, _ = app.unit(name, f'{DRIVES} --weather blocked --firewall {scene} --close-at 24')
        return more + order(log, f"[weather] the unit's firewall: {says}\n", 'main.qml gets weatherSays Blocked by the unit, error 10013\n') + unlike(f'{scene}: the lookups', log.count('sim: weather lookup'), lookups) + unlike(f'{scene}: the marks', marks(name), [])

    def once():
        # five minutes later the connection is refused again, and the firewall is left alone
        log, more, _ = app.unit('weather-firewall-once', f'{DRIVES} --fixes 8 --weather blocked --firewall second --pause 20,320 --close-at 345')
        return more + unlike('the lookups five minutes later', log.count('sim: weather lookup'), 2) + unlike('how often the firewall was asked', log.count("[weather] the unit's firewall: "), 1)

    return side_by_side(opened, lambda: opened('blocked-late', 'weather-firewall-late'), lambda: opened('blocked-name', 'weather-firewall-name'), sent, lambda: scene_says('blocked', 'open for this app', 2), lambda: scene_says('second', 'refused, UDP 53, 5', 1), lambda: scene_says('exists', 'refused, sublayer, 2150760457', 1), once)


def weather_quiet():
    """an answer that stops in the middle ends the request when no byte has come for as long as https.c is told, not when the whole time is over: 3 s and 15 s here"""
    log, bad, _ = app.unit('weather-quiet', f'{DRIVES} --weather stops --exit-after 33')
    ends = [int(ms) for ms in re.findall(r'\[weather\] state 6, error 10060, status 200, (\d+) ms', log)]
    return bad + [f'requests that ended so, in ms: {ends}, not one after 3000 to 14999'] * (len(ends) != 1 or not 3000 <= ends[0] < 15000)


def weather_ended():
    """the app ended twice while it asked for the weather: the next run leaves that out and has its pictures"""
    bad = []
    for _ in range(2):
        log, more, _ = app.unit('weather-ended', f'{DRIVES} --weather answer --ends weather --exit-after 18')
        bad += more + lacks(log, 'sim: weather ends the app') + unlike('the marks', marks('weather-ended') + scenery_marks('weather-ended'), ['asking-weather'])
    log, more, _ = app.unit('weather-ended', f'{DRIVES} --weather answer --exit-after 15')
    return bad + more + lacks(log, 'main.qml gets weatherSays Left out: the app ended while asking it') + unlike('the lookups', log.count('sim: weather lookup'), 0) + unlike('the scenery', gets(log, 'scenery'), ['1', '2'])


def weather_again():
    """five minutes after one that failed it is asked for again, not before. What is older than two hours is shown no more"""
    def failed():
        bad = []
        for later, lookups in (280, 1), (320, 2):
            name = f'weather-after-{later}'
            log, more, _ = app.unit(name, f'{DRIVES} --fixes 8 --weather names --pause 16,{later} --exit-after {19 + later}')
            bad += more + unlike(f'the lookups {later} s later', log.count('sim: weather lookup'), lookups)
        return bad

    def old():
        log, more, _ = app.unit('weather-old', f'{DRIVES} --fixes 8 --weather answer --pause 17,7300 --exit-after 7321')
        return more + unlike('the weather of a car that slept', [gets(log, n) for n in WEATHER[:2]], [['', 'snow', '', 'snow'], ['-100', '-3', '-100', '-3']])

    return side_by_side(failed, old)


QML_RULES = (                                                   # what it is, and how it looks; the last three look into texts too
    ('a property with that name', r'\bproperty\s+[\w.<>]+\s+((?:z|right|left|top|bottom|long|on\w*)\b)'), ('on as a name', r'(\b(?:var|function|id\s*:)\s*on\b)'),
    ('newer JavaScript than ES5', r'(=>|`|\b(?:let|const|class)\s+\w+)'), ('text under 24 pixels', r'(pixelSize\s*:\s*(?:1?\d|2[0-3])\b(?!\.))'),
    ('wrong in the unit, ask Maths.js', r'(\bMath\b\s*(?:\.\s*(?:sin|cos|tan|log|pow)\b|[^\s.]))'),       # Math by another name or in brackets hides which
    ('another import than QtQuick 2.0 and a script beside it', r'^\s*(import\s+(?!QtQuick 2\.0\s*$|"\w+\.js" as \w+\s*$).+)'), ('SVG', r'([\w-]*\.svg\b)'), ('JPEG', r'([\w-]*\.jpe?g\b)'))
COUNTERS = {'index', 'i', 'n', 'delta', 'length'}               # these names are whole numbers everywhere in qml/, and so is what is declared as int


def rests(code, whole):
    """every % in it that may get a number with a fraction: the unit gets that wrong too. The innermost brackets first, each of which then stands as a whole number, 0, or as another one, 0.5"""
    sure = lambda t: '/' not in t and all(w.isdigit() or w.rsplit('.')[-1] in whole for w in re.findall(r'[\w.]+', t))
    def among(text):
        for m in re.finditer('%', text):
            left, right = re.search(r'(?:[\w.]+\s*[*/]\s*)*[\w.]+\s*$', text[:m.start()]), re.match(r'\s*[\w.]+', text[m.end():])
            if not left or not right or not sure(left[0]) or not sure(right[0]): yield f'{left[0].strip() if left else "?"} % {right[0].strip() if right else "?"}'
    found = []
    while m := re.search(r'([\w.]*)\(([^()]*)\)', code):
        found += among(m[2])
        code = code[:m.start()] + ('0' if m[1] in ('Math.floor', 'Math.round', 'Math.ceil') or not m[1] and sure(m[2]) else '0.5') + code[m.end():]
    return found + list(among(code))


def against(text, whole):
    """the rules that a QML text or a script breaks, and where; what is in its comments does not count"""
    code = re.sub(r'("(?:\\.|[^"\\\n])*")|//[^\n]*|/\*.*?\*/', lambda m: m[1] or '', text, flags=re.S)
    bare = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', code)
    return [f'{what}: {t.strip()}' for i, (what, how) in enumerate(QML_RULES) for t in re.findall(how, code if i > 4 else bare, re.M)] + [f'% on a fraction, ask Maths.js: {t}' for t in rests(bare, whole)]


def qml():
    """no file in qml/ has what Qt 5.1 or the unit is known not to take or to get wrong. First the same search in a text that breaks each rule. And the package has no picture but the icons: all others
    come in packs, and one that is copied into it by mistake would be megabytes that every car fetches again with every update"""
    sample = """import QtQuick 2.0
import "Maths.js" as Maths
import QtQuick.Controls 1.0   // property int left
Item { property real right: 1; property int lefts; property bool only; function f(on) { var on = 1; let a = "let b"; return a => a }
Text { font.pixelSize: 23; text: "a.svg" } Text { font.pixelSize: 24 } Image { source: "road-a.jpg" } /* b.jpg */
function g(a) { return Math.sin(a) + Math.sqrt(a) + Math . pow(a, 2) + Math["cos"](a) }
function h(a) { return (index * 3 + a.lefts) % 8 * 1.5 + (Math.floor(a / 0.4) - 1) % (2 * index) + [index % 2 ? a : 0, "5 % a"].length }
function k(a) { return a % 2 + index * 0.6 % 1 + (index / 3) % 4 + index % a.height + [1][0] % 2 + Math.max(index, 1) % 7 } }"""
    want = ['a property with that name: right', 'a property with that name: only', 'on as a name: var on', 'newer JavaScript than ES5: let a', 'newer JavaScript than ES5: =>', 'text under 24 pixels: pixelSize: 23',
            'wrong in the unit, ask Maths.js: Math.sin', 'wrong in the unit, ask Maths.js: Math . pow', 'wrong in the unit, ask Maths.js: Math[', 'another import than QtQuick 2.0 and a script beside it: import QtQuick.Controls 1.0', 'SVG: a.svg', 'JPEG: road-a.jpg',
            *(f'% on a fraction, ask Maths.js: {t}' for t in ('a % 2', 'index * 0.6 % 1', '0.5 % 4', 'index % a.height', '? % 2', '0.5 % 7'))]
    files = {f.name: f.read_text(encoding='utf-8') for f in sorted((app.pkg / 'qml').rglob('*')) if f.suffix in ('.qml', '.js')}
    whole = COUNTERS | set(re.findall(r'\bproperty int (\w+)', ''.join(files.values()))) - set(re.findall(r'\bproperty real (\w+)', ''.join(files.values())))
    beside = sorted(f.relative_to(app.pkg / 'qml').as_posix() for f in (app.pkg / 'qml').rglob('*') if f.is_file() and f.suffix not in ('.qml', '.js', '.ttf'))
    icons = 'close', 'i-average', 'i-coolant', 'i-frost', 'i-fuel', 'i-gearbox', 'i-outside', 'i-range', 'i-range-l', 'i-tyre', 'i-tyre-a', 'i-tyre-w', 'mark', 'mark-l', 'more'
    return unlike('the pictures in the package', beside, sorted(f'img/{n}.png' for n in icons)) + unlike('found in the sample', against(sample, COUNTERS | {'lefts'}), want) + [f'{name}: {b}' for name, text in files.items() for b in against(text, whole)]


def items(item):
    """an item of the page, and all that is in it"""
    yield item
    for c in item.childItems(): yield from items(c)


def seen(item, whole=1.0):
    """those of them that can be seen"""
    whole *= item.opacity()
    if not item.isVisible() or whole < 0.01: return
    yield item
    for c in item.childItems(): yield from seen(c, whole)


def is_a(item, kind): return item.inherits(kind)               # the page's own kinds too, such as Say, which is a QQuickText


def gives_pictures(p):
    """what host/provider.c does: image://glance/NAME is that picture of pictures/list.json, no larger than it is asked for. One of p.refused cannot be had: the page gets a clear point"""
    from PySide6.QtCore import Qt, QUrl
    from PySide6.QtGui import QImage
    from PySide6.QtQml import QQmlComponent
    from PySide6.QtQuick import QQuickImageProvider
    p.refused, p.unlisted = set(), set()
    asked = threading.Event()

    class Pictures(QQuickImageProvider):
        def __init__(self): super().__init__(QQuickImageProvider.Image, QQuickImageProvider.ForceAsynchronousImageLoading)

        def requestImage(self, name, size, wanted):
            asked.set()
            if name not in LISTED: p.unlisted.add(name)
            if name in p.refused or name not in LISTED:
                im = QImage(1, 1, QImage.Format_ARGB32_Premultiplied)
                im.fill(Qt.transparent)
            else: im = QImage(str(next(f for end in ('png', 'jpg') if (f := PICTURES / f'{name}.{end}').exists())))
            size.setWidth(im.width())
            size.setHeight(im.height())
            ratio = min(1, *(most / own for most, own in ((wanted.width(), im.width()), (wanted.height(), im.height())) if most > 0), 1)
            return im if ratio == 1 else im.scaled(round(im.width() * ratio), round(im.height() * ratio), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

    p.view.engine().addImageProvider('glance', Pictures())
    # Qt's reader asks for the provider's kind while it holds the lock of its queue. The first time PySide wants Python's lock for the answer, and the page's thread, which has that one, may wait for
    # the queue: neither would go on. So the first picture comes while this thread sleeps
    first = QQmlComponent(p.view.engine())
    first.setData(b'import QtQuick 2.0\nImage { asynchronous: true; source: "image://glance/img/pool" }', QUrl())
    image = first.create()
    if not asked.wait(20): p.bad.append('Qt does not ask the provider')
    image.deleteLater()


def held(p):
    """{picture: bytes} that the page has loaded or is loading: 4 bytes a point, a picture once in each size however many items show it. One of the list has its name there, an icon its file"""
    found = {}
    for i in items(p.root):
        source = i.property('source') if is_a(i, 'QQuickImage') else None
        if source is not None and source.toString():
            size = i.property('sourceSize')
            found.setdefault(source.toString().rsplit('/qml/', 1)[-1].removeprefix('image://glance/'), set()).add((size.width(), size.height()))
    return {name: sum(w * h * 4 for w, h in sizes) for name, sizes in found.items()}


def big(pictures): return {n: b for n, b in pictures.items() if not n.startswith('img/i-') and n not in ICONS}


PICTURES = HERE.parent / 'pictures'
LISTED = {q['name']: LIST['packs'][q['pack']]['road'] for q in LIST['pictures']}      # the road whose sheet it is, '' for a still picture
ICONS = {f'img/{n}{end}.png' for n in ('mark', 'more', 'close') for end in ('', '-l')}
MODES, SCENES = ('comfort', 'eco', 'dynamic', 'offroad'), ('day', 'dusk', 'night', 'rainday', 'rainnight', 'snowday', 'snownight')
SHEETS = ('a', 'b', 'as0', 'as1', 'bs0', 'bs1')                 # of one road
NOTHING = dict(tyre1=-1, tyre2=-1, tyre3=-1, tyre4=-1, tyreRaw1=-1, tyreRaw2=-1, tyreRaw3=-1, tyreRaw4=-1, range=-1, speed=-1, fuelNow=-1, fuelAverage=-1, heading=-1,
               outside=-100, turbo=-1000, coolant=-1000, gearbox=-1000, lamps=-1, mode='comfort', paintIndex=0, paintSaved=1, hour='', weather='', partsState=0, partsOpen=0,
               moonHeight=-1000, moonDirection=-1000, moonPhase=-1000, moonTilt=-1000, picturesTaken=1, picturesHave=0, picturesAll=0, stillsHave=0, stillsAll=0, packsSays='')
REFUSED = 'The server refused the rest. Next try at the next start'     # the longest that host/sources.c says of the pictures
FULL, TILE, HIDDEN = (10, 56, 748, 856, 1), (8, 499, 748, 397, 0), (10, 56, 0, 856, 1)


def tell(p, **values):
    for name, v in values.items():
        if p.get(name) is None: p.bad.append(f'main.qml has no property {name}')
        p.set(name, v)


def until(p, what, true, seconds=20, watch=None):
    """waits for something, however slow the computer is; watch() is called on the way"""
    for _ in range(int(seconds * 40)):
        if watch: watch()
        if true(): return
        p.wait(25)
    p.bad.append(f'{what}: not after {seconds} s')


def comes(p, what, get, want, seconds=5):
    """what is shown becomes right within that time: some of it fades or slides in"""
    for _ in range(seconds * 40):
        if get() == want: return
        p.wait(25)
    p.expect(what, get(), want)


def text_of(p, name):
    thing = p.find(name)
    return thing.property('text') if thing and thing in list(seen(p.root)) else None


def numbers(p, name):
    """(label, value, unit) of what is shown under that name, from left to right"""
    found = [i for i in seen(p.root) if i.objectName() == name]
    return [tuple(i.property(k) for k in ('label', 'shown', 'unit')) for i in sorted(found, key=lambda i: i.mapToScene(i.boundingRect().topLeft()).x())]


def click(p, x, y):
    """a finger at that place of the screen"""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    QTest.mouseClick(p.view, Qt.LeftButton, Qt.NoModifier, QPoint(int(x), int(y)))
    p.app.processEvents()


def touch(p, label):
    """taps the number with that name"""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    p.wait()                                                    # a row puts its numbers into their places with the next frame
    for i in seen(p.root):
        if i.objectName() == 'fact' and i.property('label') == label:
            QTest.mouseClick(p.view, Qt.LeftButton, Qt.NoModifier, i.mapToScene(i.boundingRect().center()).toPoint())
            p.app.processEvents()
            return
    p.bad.append(f'no number is named {label}')


def press(p, name):
    """taps what can be seen with that name, also what a Repeater has made, which find() does not reach"""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    for i in seen(p.root):
        if i.objectName() == name:
            QTest.mouseClick(p.view, Qt.LeftButton, Qt.NoModifier, i.mapToScene(i.boundingRect().center()).toPoint())
            p.app.processEvents()
            return
    p.bad.append(f'nothing that can be seen is named {name}')


def page_words(p):
    """What can go wrong unnoticed: "All closed" or "Parked" when nobody knows that; a tyre without a value that reads as low, or a low one that is passed over;
    a value of 0 or below taken for an unknown one; a wrong corner; a row for what no source gives, or for what the ring has already; the first number of a mode missing from the tile."""
    def says(what, title, second, **values):
        tell(p, **NOTHING); tell(p, **values)
        p.expect(f'title, {what}', text_of(p, 'title'), title)
        p.expect(f'second line, {what}', text_of(p, 'second'), second)
    p.place(*TILE)
    says('nothing known', 'Glance', '')
    p.expect('numbers, nothing known', numbers(p, 'fact') + numbers(p, 'figure'), [])
    says('stands', 'Parked', '', speed=0)
    says('without a baseline', 'Tap All is shut now', 'Under the round button, once all is shut', speed=0, partsState=1, partsOpen=1)
    says('all shut', 'All closed', 'Parked', speed=0, partsState=2)
    says('all shut, speed not known', 'All closed', '', partsState=2)
    says('all shut, rolls', 'All closed', '', partsState=2, speed=2)
    says('6 degrees', 'All closed', 'Parked, 6 °C outside', speed=0, partsState=2, outside=6)
    says('1 degree below 0', 'Parked', '\u22121 °C outside', speed=0, outside=-1)
    says('door 1', 'Front left door open', 'Parked', speed=0, partsState=2, partsOpen=0b1)
    says('door 1, tailgate, roof', 'Front left door open', 'Also open: tailgate, roof', speed=0, partsState=2, partsOpen=0b1000010001)
    says('doors 2 and 4, window 3', '2 doors open', 'Also open: rear left window', speed=0, partsState=2, partsOpen=0b0010001010)
    says('two doors', '2 doors open', 'Parked', speed=0, partsState=2, partsOpen=0b0000000011)
    says('tyre at 2.25', 'Parked', '', speed=0, tyre1=2250, tyreRaw1=90)
    says('tyre under 2.25', 'Front left tyre is low', 'Parked', speed=0, tyre1=2249, tyreRaw1=89)
    says('tyre 4 low', 'Rear right tyre is low', 'Open: tailgate', speed=0, tyre4=1000, tyreRaw4=40, partsState=2, partsOpen=0b10000)
    says('tyre without a value', 'Parked', '', speed=0, tyre3=-1, tyreRaw3=255)
    says('tyres 2 and 3 low', '2 tyres are low', 'Parked', speed=0, tyre2=2000, tyreRaw2=80, tyre3=2100, tyreRaw3=84)

    # while pictures are missing the middle of the page says so, and only then: not when there are none for another reason
    title, held, much, stick = 'Loading the pictures', 'Pictures are missing', '3 of 11 MB', 'Or copy the folder Glance-pictures to a USB stick'
    missing, network, room = dict(speed=0, stillsHave=3180, stillsAll=10551), 'raw.githubusercontent.com not found, error 11001', 'Not asked: too little room on the disk'
    for what, values, words, bar in (
            ('all is there', dict(speed=0, stillsHave=10551, stillsAll=10551), [], None), ('a picture is missing, and the others are shown', dict(missing, scenery=1), [], None),
            ('not asked yet', dict(missing, packsSays='Not asked yet'), [title, much, stick], 0.3), ('not asked for a reason', dict(missing, packsSays=room), [held, much, room, stick], 0.3),
            ('they come', dict(missing, packsSays='The server answers'), [title, much, stick], 0.3), ('asked', dict(missing, packsSays='Asked, nothing yet'), [title, much, stick], 0.3),
            ('asked again', dict(missing, packsSays='Asked again, nothing yet'), [title, much, stick], 0.3), ('there is a reason', dict(missing, packsSays=network), [held, much, network, stick], 0.3),
            ('they come in the drive', dict(missing, speed=84, packsSays='The server answers'), [title, much], None), ('a reason in the drive', dict(missing, speed=84, packsSays=network), [held, much], None),
            ('none are taken', dict(missing, picturesTaken=0, packsSays='Not asked yet'), ['This unit takes no pictures'], None), ('none are taken in the drive', dict(speed=84, picturesTaken=0), ['This unit takes no pictures'], None)):
        tell(p, **NOTHING); tell(p, **{'scenery': 0, **values})
        for place in TILE, FULL:
            p.place(*place)
            shown = [i for i in seen(p.root) if i.objectName().startswith('missing')]
            p.expect(f'the middle of the page, {what}', [i.property('text') for i in shown if is_a(i, 'QQuickText')], words)
            p.expect(f'its bar, {what}', [round(i.property('part'), 1) for i in shown if i.objectName() == 'missingBar'], [] if bar is None else [bar])
        p.find('car').setProperty('driving', False)
    tell(p, scenery=0); p.place(*TILE)

    known = dict(tyre1=2600, tyre2=2575, tyre3=2700, tyre4=2650, tyreRaw1=104, tyreRaw2=103, tyreRaw3=108, tyreRaw4=106, range=430, fuelNow=74, fuelAverage=86, heading=42)
    engine = dict(outside=-1, coolant=91, gearbox=84, turbo=60)
    tell(p, **NOTHING); tell(p, **known, speed=0)
    comes(p, 'numbers in the tile, parked', lambda: numbers(p, 'fact'), [('Range', '430', ''), ('Tyres', '2.6', 'bar'), ('Fuel use', '8.6', 'l/100')])
    p.place(*FULL)
    touch(p, 'Tyres')
    comes(p, 'all tyres', lambda: numbers(p, 'fact'), [('Front left', '2.6', 'bar'), ('Front right', '2.6', 'bar'), ('Rear left', '2.7', 'bar'), ('Rear right', '2.6', 'bar')])
    touch(p, 'Rear left')
    comes(p, 'back to the numbers', lambda: [n[0] for n in numbers(p, 'fact')], ['Range', 'Tyres', 'Fuel use'])

    fuel, average, tyres, heading = ('Last km', '7.4', 'l/100'), ('Average', '8.6', 'l/100'), ('Tyres', '2.6', 'bar'), ('Heading', 'NE', '42°')
    coolant, gearbox, outside = ('Coolant', '91', '°C'), ('Gearbox', '84', '°C'), ('Outside', '\u22121', '°C')
    for mode, all_known, today, figure, figure_today in (
            ('comfort', [coolant, gearbox, outside, fuel], [average, tyres, heading], ('Turbo', '0.6', 'bar'), ('Last km', '7.4', 'l/100')),
            ('eco', [average, outside, tyres, heading], [average, tyres, heading], ('Last km', '7.4', 'l/100'), ('Last km', '7.4', 'l/100')),
            ('dynamic', [coolant, gearbox, fuel, average], [fuel, tyres], ('Turbo', '0.6', 'bar'), ('Average', '8.6', 'l/100')),
            ('offroad', [gearbox, coolant, tyres, outside], [tyres, average], heading, heading)):
        for what, values, facts, one in (mode, {**known, **engine}, all_known, figure), (mode + ' today', known, today, figure_today):
            tell(p, **NOTHING); tell(p, **values, mode=mode, speed=84)
            p.place(*FULL)
            comes(p, f'numbers, {what}', lambda: numbers(p, 'fact'), facts)
            comes(p, f'the one number, {what}', lambda: numbers(p, 'figure'), [one])
            comes(p, f'shift lights, {what}', lambda: any(i.objectName() == 'lights' for i in seen(p.root)), what == 'dynamic')
            p.expect(f'title, {what}', text_of(p, 'title'), None)
            p.expect(f'speed and range, {what}', (text_of(p, 'speed'), text_of(p, 'range')), ('84', '430'))
            p.place(*TILE)
            comes(p, f'numbers in the tile, {what}', lambda: numbers(p, 'fact'), facts[:1])
            comes(p, f'the one number in the tile, {what}', lambda: numbers(p, 'figure'), [one])
    tell(p, **NOTHING); tell(p, speed=84)
    p.expect('drives, nothing known', (numbers(p, 'fact'), numbers(p, 'figure'), text_of(p, 'range')), ([], [('Last km', '\u2013', 'l/100')], '\u2013'))
    uses = lambda: p.find('car').property('uses').toVariant()
    before = len(uses())
    tell(p, fuelNow=400); tell(p, fuelNow=152)
    p.find('car').setProperty('driving', False)
    p.expect('a bar for each kilometre, also after a stop', uses()[before:], [40, 15.2])
    tell(p, **NOTHING); tell(p, speed=0); tell(p, speed=84)

    from PySide6.QtCore import QPointF
    # from the second kilometre on Comfort and Eco have a bar for each of the last thirty in the fourth place of the row, 551 px into the page, however many numbers are known. One that is not known is none, and no new one when it comes back
    def bars(): return [(round(i.mapToScene(QPointF(0, 0)).x()) - p.get('placeX'), i.property('label'), [(round(b.height(), 1), b.property('color').name()) for b in sorted(seen(i), key=lambda b: b.x()) if b.objectName() == 'kilometre'])
                        for i in seen(p.root) if i.objectName() == 'kilometres']
    p.find('car').setProperty('uses', [])
    p.place(*FULL)
    tell(p, **known, **engine, mode='eco')
    comes(p, 'the row after one kilometre', lambda: (numbers(p, 'fact'), bars()), ([average, outside, tyres, heading], []))
    for n in 40, 400, -1, 400, 0: tell(p, fuelNow=n)
    for mode, high, facts in ('comfort', '#bfe8ff', [coolant, gearbox, outside]), ('eco', '#a6f0be', [average, outside, tyres]):
        for what, values, row in (mode, {**known, **engine}, facts), (mode + ' today', known, [average, tyres, heading]):
            tell(p, **NOTHING); tell(p, **{**values, 'fuelNow': 0}, mode=mode, speed=84)
            p.place(*FULL)
            comes(p, f'the row after four kilometres, {what}', lambda: (numbers(p, 'fact'), bars()), (row, [(551, 'Last 4 km', [(21.3, '#ffffff'), (11.5, '#ffffff'), (46.0, high), (3.0, '#ffffff')])]))
            p.place(*TILE)
            comes(p, f'the bars in the tile, {what}', bars, [])
    p.place(*FULL)
    tell(p, **NOTHING); tell(p, fuelNow=0, speed=84)
    comes(p, 'the row when the average is not known: no bar is above it', lambda: (numbers(p, 'fact'), bars()), ([], [(551, 'Last 4 km', [(21.3, '#ffffff'), (11.5, '#ffffff'), (46.0, '#ffffff'), (3.0, '#ffffff')])]))
    for n in range(100, 131): tell(p, fuelNow=n)
    comes(p, 'the bars after 35 kilometres', lambda: [(label, len(found)) for _, label, found in bars()], [('Last 30 km', 30)])
    for mode in 'dynamic', 'offroad':
        tell(p, **known, **engine, mode=mode)
        comes(p, f'the row with its own four numbers, {mode}', lambda: (len(numbers(p, 'fact')), bars()), (4, []))
    p.place(*TILE)
    tell(p, **NOTHING); tell(p, speed=84)
    for what, values, want in (('turbo below the air outside', dict(turbo=-40), ('Turbo', '\u22120.4', 'bar')), ('north', dict(mode='offroad', heading=0), ('Heading', 'N', '0°')),
                               ('nearly north', dict(mode='offroad', heading=350), ('Heading', 'N', '350°')), ('no heading', dict(mode='offroad', heading=-1), ('Heading', '\u2013', ''))):
        tell(p, mode='comfort', turbo=-1000); tell(p, **values)
        p.expect(f'the one number, {what}', numbers(p, 'figure'), [want])
    tell(p, mode='comfort', partsState=2, partsOpen=0b10000, range=430)
    p.expect('drives with the tailgate open', (text_of(p, 'title'), text_of(p, 'second')), ('Tailgate open', '84 km/h, range 430'))


def page_maths(p):
    """What can go wrong unnoticed: a door's leaf, a wave or a drop stands a little beside its place, and that only at some angles, or after a long drive. Maths.js against Python's own
    mathematics, over what the page asks of it: the waves of a road after 600 km, parts of 0 to 1 to the powers that a drop and a band have, and the numbers from which the drops get their places"""
    import json
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent
    asks = QQmlComponent(p.view.engine())
    asks.setData(b"""import QtQuick 2.0
import "Maths.js" as Maths
Item { property string what; property string rows: "[]"
    property string said: JSON.stringify(JSON.parse(rows).map(function (r) { return ({ sine: Maths.sine, cosine: Maths.cosine, power: Maths.power, rest: Maths.rest })[what].apply(null, r) })) }""",
                 QUrl.fromLocalFile(str((app.pkg / 'qml/asks.qml').resolve())))
    maths = asks.create()
    if not maths: p.bad.append(f'Maths.js does not load: {asks.errorString()}'); return
    def near(what, rows, right, apart):
        """the row that is the furthest from what is right"""
        for name, v in ('rows', '[]'), ('what', what), ('rows', json.dumps(rows)): maths.setProperty(name, v)
        off, row, got = max((math.inf if g is None else abs(g - right(*r)), r, g) for r, g in zip(rows, json.loads(maths.property('said')), strict=True))
        if off > apart: p.bad.append(f'{what} of {row}: {got}, not {right(*row)}')
    dice = random.Random(1)
    angles = [[a * math.pi / 4 + b] for a in range(-12, 13) for b in (-1e-9, 0, 1e-9)] + [[dice.uniform(-8, 8)] for _ in range(2000)] + [[dice.uniform(-4e6, 4e6)] for _ in range(2000)]
    near('sine', angles, math.sin, 1e-7)
    near('cosine', angles, math.cos, 1e-7)
    near('power', [[b, e] for e in (0.7, 1.3) for b in (0, 1e-6, 0.03, 1, *(dice.random() for _ in range(1000)))], math.pow, 1e-5)
    near('rest', [[dice.uniform(-1e6, 1e6), b] for b in (1, 2.6, 16, 24, 30, 38, 60, 360) for _ in range(500)] + [[7, 7], [0, 60], [-7, 7]], lambda a, b: a % b, 1e-9)
    near('rest', [[dice.randrange(1, 2147483647) * 16807, 2147483647] for _ in range(2000)], lambda a, b: a % b, 0)


def page_drives(p):
    """What can go wrong unnoticed: the picture changes at a red light, or when the position is lost for a moment; it never comes back to the parked car;
    the display stays above the value after its run at the start, or makes that run when only the look has changed."""
    tell(p, **NOTHING); tell(p, speed=0); p.place(*TILE)
    drives = lambda: text_of(p, 'speed') is not None
    until(p, 'parked again after the part before', lambda: not drives(), 25)
    for speed, want in (2, None), (-1, None), (3, '3'), (2, '2'), (-1, '\u2013'), (0, '0'):
        tell(p, speed=speed)
        p.expect(f'the speed above the road at {speed}', text_of(p, 'speed'), want)
    p.wait(3000)
    tell(p, speed=-1); tell(p, speed=0)
    start = time.monotonic()
    p.wait(18000)
    p.expect('drives after 18 s at 0', drives() or time.monotonic() - start > 20, True)
    until(p, 'parked after 20 s at 0', lambda: not drives(), 6)
    p.expect('title after the drive', text_of(p, 'title'), 'Parked')

    part = lambda: p.find('lights').property('part')
    tell(p, mode='dynamic', turbo=60)
    own = part()
    p.expect('the lights at 0.6 bar, not all and not none', 0.1 < own < 0.9, True)
    tell(p, speed=50)
    until(p, 'the display runs to its end as the drive starts', lambda: part() > 0.95, 5)
    comes(p, 'and back to the value', part, own)
    tell(p, mode='comfort'); p.wait(500); tell(p, mode='dynamic')
    after = []
    for _ in range(80): after.append(part()); p.wait(25)
    p.expect('the most that the lights show after a change of the look', max(after), own)
    tell(p, speed=0)
    p.find('car').setProperty('driving', False)


def page_sheet(p):
    """What can go wrong unnoticed: a button that tells the program nothing, or another thing; a raw number in the wrong place; the page takes a look by itself."""
    none, marks, looks = '\u2013', ('Door', 'Window', 'Tailgate', 'Gear', 'Lights', 'Other'), {'Comfort': 'comfort', 'Eco': 'eco', 'Dynamic': 'dynamic', 'Offroad': 'offroad'}
    def shows(what, **want):
        for name, text in want.items():
            thing = p.find('full' + name)
            p.expect(f'full{name}, {what}', thing and thing.property('value'), text)
    tell(p, **NOTHING); p.place(*TILE)
    p.told.clear()
    p.tap('fullScreen')
    p.expect('told to the program', p.told, [('wantsFullScreen',)])
    p.place(*FULL)
    p.tap('openSheet')
    until(p, 'the sheet is up', lambda: p.find('sheet').property('y') == 0)
    shows('at first', Tyre1=none, Raw1=none, Range=none, Speed=none, Open=none, Mark='')
    p.shot('sheet-unknown')
    tell(p, tyre1=2600, tyre2=2575, tyre3=-1, tyre4=1000, tyreRaw1=104, tyreRaw2=103, tyreRaw3=255, tyreRaw4=40, range=750, speed=0, partsState=1,
         liveSays='Works', moreSays='Works', settingsSays='Works', positionSays='It comes', motionSays='It comes and fits the position', weatherSays='api.open-meteo.com not found, error 11001', picturesHave=31180, picturesAll=42391, packsSays='The server answers', liveRaw='0:2 4:0 5:1 1 1 1 9:0 0 0 12:0 0 0 24:97 33 506 750', moreRaw='0:2 1 1 1 1 5:1 1 1 1 9:1 10:0 0 0 0',
         beforeSays='The run before ended without a word: hidden, 1610 s after the unit started, 2026-12-28 14:02:31 UTC')
    shows('known', Tyre1='2.60', Tyre2='2.58', Tyre3=none, Tyre4='1.00', Raw1='104', Raw3='255', Range='750', Speed='0', Open='First tap All is shut now, when all is shut')
    shows('known', Live='Works', Position='It comes', Motion='It comes and fits the position', Weather='api.open-meteo.com not found, error 11001', Pictures='31 of 42 MB. The server answers', LiveRaw=p.get('liveRaw'), MoreRaw=p.get('moreRaw'), Before=p.get('beforeSays'))
    p.shot('sheet-needs-shut')
    tell(p, packsSays=REFUSED)
    p.expect('a long reason is cut', p.find('fullPictures').property('truncated'), False)
    p.expect('the lines of a long reason', p.find('fullPictures').property('lineCount'), 2)
    p.told.clear()
    for name in ('allShut', *('mark' + m for m in marks), *('look' + n for n in looks)): p.tap(name)
    p.expect('told to the program', p.told, [('allShut',), *(('marked', m) for m in marks), *(('wantsLook', w) for w in looks.values())])
    p.expect('the look, until the program sets it', p.get('mode'), 'comfort')
    tell(p, partsState=2, partsOpen=0b1000010001, markSays='Mark 6: Other, 14:12:05 UTC', shutSays='Not kept: the car does not give the doors')
    shows('open', Open='Door 1, Tailgate, Roof', Mark='Mark 6: Other, 14:12:05 UTC', Shut='Not kept: the car does not give the doors')
    p.shot('sheet')
    fits(p, 'the sheet')
    p.tap('closeSheet')
    until(p, 'the sheet is gone', lambda: p.find('sheet') not in list(seen(p.root)))


def page_tabs(p):
    """What can go wrong unnoticed once the sheet has its parts, with the first picture: the button that the page asks for is not in front; a button that tells the program nothing;
    the pictures come and take away what somebody is reading; a card that takes another look than the one it shows, or takes it without the program; an unknown value that reads as a number; road pictures that stay in memory behind the other parts."""
    marks = 'Door', 'Window', 'Tailgate', 'Gear', 'Lights', 'Other'
    roads = lambda: sorted(n for n in held(p) if n.startswith('run/'))
    front = lambda name: p.find(name) is not None and p.find(name) in list(seen(p.root))
    tell(p, **NOTHING); tell(p, scenery=1, speed=0, hour='day', partsState=1, tyre1=2600, tyre2=2575, tyre4=1000, tyreRaw1=104, tyreRaw2=103, tyreRaw3=255, tyreRaw4=40, range=750, fuelNow=74, fuelAverage=86, outside=-1)
    p.place(*FULL)
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving') and p.find('stage').property('up') == 1, 25)
    p.tap('openSheet')
    until(p, 'the sheet is up', lambda: p.find('sheet').property('y') == 0)
    p.expect('in front without a baseline', front('allShut'), True)
    p.tap('closeSheet')
    until(p, 'the sheet is gone', lambda: not front('sheet'))
    tell(p, scenery=0, partsState=0)
    p.tap('openSheet')
    until(p, 'the sheet is up without pictures', lambda: p.find('sheet').property('y') == 0)
    tell(p, scenery=1)
    until(p, 'the pictures come while it is open', lambda: p.find('stage').property('up') == 1)
    p.expect('what was read stays in front', (front('allShut'), front('fullPosition')), (True, True))
    p.told.clear()
    for name in ('allShut', *('mark' + m for m in marks)): p.tap(name)
    p.expect('told to the program', p.told, [('allShut',), *(('marked', m) for m in marks)])
    fits(p, 'Diagnostics'); p.shot('sheet-diagnostics')
    press(p, 'tabAppearance')
    stills = ['run/comfort-day-still', 'run/dynamic-night-still', 'run/eco-dusk-still', 'run/offroad-day-still']
    until(p, 'the four roads', lambda: roads() == stills and all(held(p).values()))
    p.expect('Diagnostics behind Appearance', front('allShut'), False)
    p.told.clear()
    for look in MODES: press(p, 'choose' + look)
    p.expect('told to the program by the cards', p.told, [('wantsLook', m) for m in MODES])
    p.expect('the look, until the program sets it', p.get('mode'), 'comfort')
    p.told.clear()
    for finish in ('Blue', 'Graphite', 'Sage', 'White'): press(p, 'paint' + finish)
    p.expect('told to the program by the colours', p.told, [('wantsPaint', n) for n in (1, 2, 3, 0)])
    p.expect('the colour, until the program sets it', p.get('paintIndex'), 0)
    tell(p, paintSaved=0)
    p.wait(300)
    fits(p, 'Appearance'); p.shot('sheet-appearance')
    press(p, 'tabOverview')
    until(p, 'the four roads are gone', lambda: roads() == [])
    p.wait(300)
    values = [i for i in seen(p.find('sheet')) if not is_a(i, 'QQuickText') and i.property('text') is not None]
    at = lambda i: (round(i.mapToScene(i.boundingRect().topLeft()).y()), i.mapToScene(i.boundingRect().topLeft()).x())
    p.expect('the numbers', [i.property('text') for i in sorted(values, key=at)], ['750', '7.4', '8.6', '\u22121', '\u2013', '\u2013', '2.6', '2.6', '\u2013', '1.0'])
    fits(p, 'Overview'); p.shot('sheet-overview')
    p.tap('closeSheet')
    until(p, 'the sheet is gone', lambda: p.find('sheet') not in list(seen(p.root)))


def page_guide(p):
    """What can go wrong unnoticed in the guide of the parked session: a step covers the button or the line that it speaks of; its words are cut;
    it is gone, or behind Overview, when the sheet comes back; reading it tells the program something."""
    front = lambda name: p.find(name) is not None and p.find(name) in list(seen(p.root))
    tell(p, **NOTHING); tell(p, scenery=1, speed=0, hour='day', partsState=2, partsOpen=1, tyre1=2600, tyreRaw1=104, range=750, positionSays='It comes', motionSays='Not asked yet', liveRaw='0:2 4:0 5:1 1 1 1 9:0 0 0 12:0 0 0 24:97 33 506 750', moreRaw='0:2 1 1 1 1 5:1 1 1 1 9:1 10:0 0 0 0',
         markSays='Mark 6: Other, 14:12:05 UTC', shutSays='Not kept: the car does not give the doors', beforeSays='The run before ended without a word: full screen, 161000 s after the unit started, 2026-12-28 14:02:31 UTC')
    p.place(*FULL)
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving') and p.find('stage').property('up') == 1, 25)
    p.tap('openSheet')
    until(p, 'the sheet is up', lambda: p.find('sheet').property('y') == 0)
    press(p, 'tabDiagnostics')
    p.wait(300)
    fits(p, 'Diagnostics with the way to the guide')
    p.told.clear()
    press(p, 'whatToDo')
    says = {1: 'The USB stick is for the last step', 2: 'tap All is shut now', 3: 'Open one door', 4: 'engine running', 5: 'light switch', 6: 'Tap Tyres if it is there', 7: 'Plug the iPhone in', 8: 'Unplug the iPhone, put the USB stick in'}
    marks = ('Door', 'Window', 'Tailgate', 'Gear', 'Lights', 'Other')
    needs = {3: ('Door', 'Window', 'Tailgate', 'Other'), 4: ('Gear',), 5: ('Lights',)}
    asks = {1: ('fullLive', 'fullPosition', 'fullMotion'), 2: ('allShut', 'fullShut'), 3: ('markDoor', 'markWindow', 'markTailgate', 'markOther', 'fullOpen'), 4: ('markGear', 'fullMark'), 5: ('markLights', 'fullMark'), 6: ('closeSheet',), 7: ('before',), 8: ()}
    for n, names in asks.items():
        p.wait(200)
        p.expect(f'the step after {n - 1} times Next', p.find('guide').property('step'), n)
        p.expect(f'in front in step {n}', [name for name in names if not front(name)], [])
        fits(p, f'step {n} of the guide'); p.shot(f'guide-{n}')
        words = ' '.join(i.property('text') for i in seen(p.find('guide')) if is_a(i, 'QQuickText'))
        if says[n] not in words: p.bad.append(f'step {n} does not say {says[n]!r}: {words}')
        p.expect(f'green in step {n}', tuple(m for m in marks if front('mark' + m) and p.find('mark' + m).property('base').name() == '#1f7f48'), needs.get(n, ()))
        p.expect(f'All is shut now in step {n}', front('allShut'), n == 2)         # a tap while a door is open would keep that as shut
        if n == 2: press(p, 'allShut')
        for m in needs.get(n, ()): press(p, 'mark' + m)
        if n == 3:                                                                  # nothing is kept as shut: the button for it is not here
            tell(p, partsState=1)
            p.expect('Open without the button', p.find('fullOpen').property('value'), 'Nothing is kept as shut yet')
            fits(p, 'step 3 of the guide, nothing kept'); tell(p, partsState=2)
        if n == 7:                                                                  # the pictures are gone when another app has had the screen
            tell(p, scenery=0)
            p.wait(200)
            p.expect('the line about the run before, without pictures', (front('guide'), front('before'), front('lookComfort')), (True, True, False))
            fits(p, 'step 7 of the guide without pictures'); p.shot('guide-7-plain')
            tell(p, scenery=1)
            p.wait(200)
        if n == 6:
            p.tap('closeSheet')
            until(p, 'the sheet is gone', lambda: not front('sheet'))
            p.tap('openSheet')
            until(p, 'the sheet is up again', lambda: p.find('sheet').property('y') == 0)
            p.expect('the guide after the sheet was shut', (front('guide'), p.find('guide').property('step')), (True, 6))
            press(p, 'guideBack')
            p.expect('the step after Back', p.find('guide').property('step'), 5)
            press(p, 'guideNext')
        press(p, 'guideNext')
    p.wait(200)
    p.expect('after the last step', (front('guide'), front('whatToDo'), front('fullLive'), front('allShut')), (False, True, True, True))
    press(p, 'whatToDo'); p.wait(200); press(p, 'guideHide')
    p.expect('after Hide', (front('guide'), front('whatToDo')), (False, True))
    p.expect('told to the program during the guide', p.told, [('allShut',), *(('marked', m) for n in needs for m in needs[n])])
    p.tap('closeSheet')
    until(p, 'the sheet is gone', lambda: not front('sheet'))


def page_tile(p):
    """What can go wrong unnoticed in the diagnostics on the tile: a button that tells the program nothing, or another thing; a button where the unit takes the touches;
    a finger beside a button opens the full screen; a line has the state of another source; it stays in front, or can be opened, while the car drives."""
    marks = 'Door', 'Window', 'Tailgate', 'Gear', 'Lights', 'Other'
    says = dict(Live='liveSays', More='moreSays', Settings='settingsSays', Position='positionSays', Motion='motionSays', Weather='weatherSays', Shut='shutSays', Mark='markSays')
    front = lambda name: p.find(name) is not None and p.find(name) in list(seen(p.root))
    tell(p, **NOTHING); tell(p, scenery=0, speed=0, partsState=1, range=430, **{v: f'{v} 1' for v in says.values()})
    p.place(*TILE)
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving'), 25)
    p.expect('in front at first', front('tileSheet'), False)
    p.tap('openTileSheet')
    p.expect('in front after the tap', front('tileSheet'), True)
    lines = {i.objectName(): i.property('value') for i in seen(p.root) if i.objectName() in ['tile' + k for k in says]}
    p.expect('the lines', lines, {f'tile{k}': f'{v} 1' for k, v in says.items()})
    p.told.clear()
    for name in ('tileAllShut', *('tileMark' + m for m in marks)): press(p, name)
    p.expect('told to the program', p.told, [('allShut',), *(('marked', m) for m in marks)])
    p.told.clear()
    click(p, 144, 830)                                         # between Door and Window
    p.expect('told to the program by a finger beside the buttons', p.told, [])
    controls = [i for i in seen(p.find('tileSheet')) if is_a(i, 'QQuickMouseArea') and i.property('name')]
    p.expect('controls, and those of them that are in the banner', (len(controls), [i.property('name') for i in controls if i.mapToScene(i.boundingRect().topLeft()).y() < TILE[1]]), (8, []))
    fits(p, 'the diagnostics on the tile'); p.shot('tile-sheet')
    p.tap('closeTileSheet')
    p.expect('in front after it was closed', front('tileSheet'), False)
    p.tap('openTileSheet')
    tell(p, speed=50)
    p.expect('in front, and its button, in the drive', (front('tileSheet'), front('openTileSheet')), (False, False))
    tell(p, speed=0)
    p.find('car').setProperty('driving', False)
    p.expect('in front, and its button, after the drive', (front('tileSheet'), front('openTileSheet')), (False, True))
    tell(p, **{v: '' for v in says.values()})


def page_touch(p):
    """What can go wrong unnoticed: a control or an area takes a finger and does not say so, which reads as a touch that never came; or it gives another name."""
    def felt(what, act, *want):
        p.told.clear()
        act()
        p.expect(f'felt, {what}', [t[1] for t in p.told if t[0] == 'felt'], list(want))
    at = lambda x, y: lambda: click(p, x, y)
    p.hear('felt')
    tell(p, **NOTHING); tell(p, scenery=0, speed=0, tyre1=2600, tyre2=2575, tyre3=2700, tyre4=2650, range=430, partsState=2)
    p.place(*TILE)
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving'), 25)
    felt('the button of the tile', lambda: p.tap('fullScreen'), 'fullScreen pressed', 'fullScreen tapped')
    felt('the tile beside it', at(300, 700), 'tile pressed', 'tile tapped')
    felt('what is not ours, beside the tile', at(300, 100), 'nothing, outside the tile')
    felt('the upper button of the tile', lambda: p.tap('openTileSheet'), 'openTileSheet pressed', 'openTileSheet tapped')
    felt('what it opens, beside the buttons', at(700, 700), 'tileSheet pressed')
    p.tap('closeTileSheet')
    p.place(*FULL)
    felt('no control', at(300, 500), 'nothing at 300,500')
    felt('outside the app', at(764, 1000), 'nothing at 764,1000')
    felt('Tyres', lambda: touch(p, 'Tyres'), 'tyres pressed', 'tyres tapped')
    felt('one tyre', lambda: touch(p, 'Rear left'), 'Rear left pressed', 'Rear left tapped')
    felt('the round button', lambda: p.tap('openSheet'), 'openSheet pressed', 'openSheet tapped')
    until(p, 'the sheet is up', lambda: p.find('sheet').property('y') == 0)
    felt('the sheet beside its buttons', at(754, 908), 'sheet pressed')
    felt('a button of the sheet', lambda: p.tap('allShut'), 'allShut pressed', 'allShut tapped')
    p.tap('closeSheet')
    until(p, 'the sheet is gone', lambda: p.find('sheet') not in list(seen(p.root)))


def lies(i):
    """where the words of a text are in the window: its capitals and digits, not the line's empty edges"""
    from PySide6.QtCore import QRectF
    from PySide6.QtQml import QQmlExpression, qmlContext
    size, base, lines = i.property('font').pixelSize(), i.property('baselineOffset'), i.property('lineCount')
    wide, high = i.property('contentWidth'), i.property('contentHeight')
    left = {1: 0, 2: 1, 4: 0.5}[QQmlExpression(qmlContext(i), i, 'horizontalAlignment + 0').evaluate()[0]]     # Qt's numbers for left, right and centre: Python cannot read the property itself
    return i.mapRectToScene(QRectF(left * (i.width() - wide), base - 0.72 * size, wide, 0.74 * size + (lines - 1) * high / lines))


def fits(p, what):
    """words out of the frame, over each other or too small, and buttons too small for a finger: what the unit's own typeface may do"""
    from PySide6.QtCore import QRectF
    frame, boxes = QRectF(p.get('placeX'), p.get('placeY') - p.get('banner'), p.get('placeWidth'), p.get('placeHeight') + p.get('banner')), []
    covers = [i for i in seen(p.root) if i.objectName() in ('sheet', 'tileSheet')]
    for i in seen(covers[0] if covers else p.root):
        if is_a(i, 'QQuickMouseArea') and min(i.width(), i.height()) < 90: p.bad.append(f'{what}: a button of {i.width():.0f} x {i.height():.0f}')
        if is_a(i, 'QQuickMouseArea') and i.property('name') == '': p.bad.append(f'{what}: a button without a name for the log')
        if is_a(i, 'QQuickMouseArea') and i.childItems(): p.bad.append(f'{what}: {i.property("name")!r} has an item inside, and the unit loses the touches on it')       # Qt on the PC does not
        if not is_a(i, 'QQuickText') or not i.property('text').strip(): continue
        size, wide, box = i.property('font').pixelSize(), i.property('contentWidth'), lies(i)
        if size < 24: p.bad.append(f'{what}: {i.property("text")!r} is {size} px')
        if not frame.contains(box): p.bad.append(f'{what}: {i.property("text")!r} is not inside: {box}')
        if i.property('truncated') or wide > i.width() + 1: p.bad.append(f'{what}: {i.property("text")!r} does not fit: {wide:.0f} in {i.width():.0f} px')
        p.bad += [f'{what}: {i.property("text")!r} over {t!r}' for t, other in boxes if box.intersects(other)]
        boxes.append((i.property('text'), box))


def light(c):
    """how bright a colour is, 0 to 1, as WCAG counts it"""
    part = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * part[0] + 0.7152 * part[1] + 0.0722 * part[2]


def contrast(ink, much, ground):
    """of an ink, of which that much covers the ground: 1 is none, 21 is black on white"""
    a, b = light([i * much + g * (1 - much) for i, g in zip(ink, ground)]), light(ground)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def words(item, whole=1.0):
    """(text item, how much of it covers what is behind) of all words that can be seen"""
    whole *= item.opacity()
    if not item.isVisible() or whole < 0.01: return
    if is_a(item, 'QQuickText') and item.property('text').strip(): yield item, whole
    for c in item.childItems(): yield from words(c, whole)


def pale(p, what):
    """Words that the picture behind them swallows. The ground is what the window shows without the words. Each piece of a word as wide as a letter is high counts by
    the middle one of its points: a word half over a bright cloud is found, a star behind it is not. As WCAG: 4.5 to 1, large letters 3 to 1. A page without words
    and a word that is not wholly in the window are refused: there is nothing to measure"""
    covers = [i for i in seen(p.root) if i.objectName() in ('sheet', 'tileSheet')]
    found = list(words(covers[0] if covers else p.root))
    if not found: p.bad.append(f'{what}: no words to look at')
    kept = [(i, i.opacity()) for i, _ in found]
    for i, _ in kept: i.setOpacity(0)                           # the setter, not the property: what the page has bound to it stays
    im = p.view.grabWindow()
    for i, o in kept: i.setOpacity(o)
    im.save(str(p.out / f'ground-{re.sub("[^a-z0-9]+", "-", what.lower())}.png'))
    for i, much in found:
        size, ink, box = i.property('font').pixelSize(), i.property('color'), lies(i).toAlignedRect()
        if not im.rect().contains(box): p.bad.append(f'{what}: {i.property("text")!r} is not in the window: {box}'); continue
        pieces = max(1, round(box.width() / size))
        worst = 21
        for n in range(pieces):
            points = [im.pixelColor(x, y).getRgbF()[:3] for x in range(box.left() + n * box.width() // pieces, box.left() + (n + 1) * box.width() // pieces, 3) for y in range(box.top(), box.bottom() + 1, 3)]
            worst = min(worst, sorted(contrast(ink.getRgbF()[:3], ink.alphaF() * much, g) for g in points)[len(points) // 2])
        if worst < (3 if size >= 32 else 4.5): p.bad.append(f'{what}: {i.property("text")!r}, {size} px, stands out {worst:.1f} to 1')


# ---- the pictures ----

def cars(p): return sorted(n for n in held(p) if n.startswith('car/') and n != 'car/glass')
def sheets(p): return sorted(n for n in held(p) if LISTED.get(n))


def up(p, what, pictures, watch=None):
    """the stage has come up with these main pictures: the car on the road, or that of the scene"""
    main = lambda: sorted(n for n in held(p) if re.match(r'car/\w+-|img/(p|low)-|img/above/(floor|snow)', n))
    until(p, f'it is up, {what}', lambda: p.find('stage').property('up') == 1 and main() == sorted(pictures), 30, watch)
    p.expect(f'pictures, {what}', main(), sorted(pictures))
    p.expect(f'not loaded, {what}', [n for n, size in held(p).items() if not size], [])


def page_pictures(p):
    """What can go wrong unnoticed: a picture or a typeface before the program allows any; two scenes in memory at once, or more than the unit may stand; pictures that stay in memory
    behind another app; a picture that is missing or that nobody asks for; the page is left dark after quick changes; the wrong wheel or the wrong mode in the picture."""
    most, asked = [0, ''], {}
    def watch():
        now = held(p)
        asked.update(now)
        if sum(now.values()) > most[0]: most[:] = [sum(now.values()), ', '.join(sorted(big(now)))]
        scenes = {re.sub(r'^img/above/.*', 'above', n) for n in now if re.match(r'car/\w+-|img/(p|low)-|img/above/', n)}
        if len(scenes) > 1: p.bad.append(f'at once: {scenes}')
        roads = {LISTED[n] for n in now if LISTED.get(n)}
        if len(roads) > 1 or roads and scenes and {f'car/{r}' for r in roads} != scenes: p.bad.append(f'the road {roads} with {scenes}')
    stands, ahead = [], []
    p.root.stands.connect(stands.append)
    p.root.roadAhead.connect(ahead.append)
    tell(p, **NOTHING); tell(p, speed=0, scenery=0); p.place(*FULL)
    tell(p, hour='day', weather='rain')
    p.expect('the road of the next drive, parked and without pictures', ahead[-1:], ['comfort-rainday'])
    tell(p, hour='', weather='')
    p.expect('no road for the next drive while the hour is not known', ahead[-1:], [''])
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving'), 25)
    p.expect('pictures before any are allowed', big(held(p)), {})
    p.shot('full-plain')

    tell(p, scenery=1, paintIndex=1)                            # a colour, so that each scene paints its bodywork
    for hour, weather, scene in ('day', '', 'day'), ('', '', 'dusk'), ('night', 'clear', 'night'), ('day', 'rain', 'rainday'), ('dusk', 'rain', 'rainnight'), ('day', 'snow', 'snowday'), ('night', 'snow', 'snownight'):
        tell(p, hour=hour, weather=weather)
        up(p, f'parked, {scene}', [f'img/p-{scene}'], watch)
        if scene == 'dusk': until(p, 'birds at dusk', lambda: 'sky/bird' in held(p), 8, watch)
        p.shot(f'parked-{scene}')
    tell(p, hour='day', weather=''); p.place(*TILE)
    up(p, 'parked by day, in the tile', ['img/p-day'], watch)
    until(p, 'the pale ground of the headline', lambda: held(p).get('img/parked-title'), 5, watch)
    p.shot('tile-parked-day')
    p.place(*FULL)
    tell(p, hour='', weather='', partsState=2)
    for corner in range(4):
        name = 'Front left', 'Front right', 'Rear left', 'Rear right'
        tell(p, tyre1=2600, tyre2=2600, tyre3=2600, tyre4=2600, tyreRaw1=104, tyreRaw2=104, tyreRaw3=104, tyreRaw4=104)
        tell(p, **{f'tyre{corner + 1}': 2100, f'tyreRaw{corner + 1}': 84})
        up(p, f'{name[corner]} low', [f'img/low-{corner}'], watch)
        comes(p, f'its pressure, {name[corner]}', lambda: text_of(p, 'lowPressure'), '2.1')
        p.expect(f'the others, {name[corner]}', [n[0] for n in numbers(p, 'fact')], [n for n in name if n != name[corner]])
        p.shot(f'low-{corner}')
    tell(p, tyre1=2200, tyre2=2600, tyre3=2100, tyre4=2150, tyreRaw1=88, tyreRaw2=104, tyreRaw3=84, tyreRaw4=86)
    up(p, 'three low, the third the lowest', ['img/low-2'], watch)
    comes(p, 'the lowest pressure of three', lambda: text_of(p, 'lowPressure'), '2.1')
    tell(p, tyre1=-1, tyre2=-1, tyre3=-1, tyre4=-1, tyreRaw1=-1, tyreRaw2=-1, tyreRaw3=-1, tyreRaw4=-1)
    p.expect('the pressure of a tyre that is no longer known, while its picture goes', text_of(p, 'lowPressure'), '2.1')
    for hour, weather, parts, ground in ('day', '', 0b1000011111, 'floor'), ('', '', 0b0111100000, 'floor'), ('day', 'snow', 0b0000010000, 'snow'), ('night', 'rain', 0b0000000100, 'floor'):
        tell(p, hour=hour, weather=weather, partsOpen=parts)
        up(p, f'open, {hour} {weather}', [f'img/above/{ground}'], watch)
        p.wait(2000)
        p.shot(f'above-{hour or "dusk"}-{weather or "clear"}')
    tell(p, partsOpen=0, hour='', weather='')
    up(p, 'shut again', ['img/p-dusk'], watch)

    tell(p, speed=50, turbo=60, coolant=91, gearbox=84, outside=12, fuelNow=74, fuelAverage=86, heading=42, range=430)
    for mode in MODES:
        for scene in SCENES:
            tell(p, mode=mode, hour={'day': 'day', 'dusk': '', 'night': 'night'}.get(scene, 'day' if scene.endswith('day') else 'night'), weather=re.sub('day|night|dusk', '', scene))
            up(p, f'{mode} {scene}', [f'car/{mode}-{scene}'], watch)
            p.shot(f'road-{mode}-{scene}')
        tell(p, outside=-1)                                     # from the second look on it is cold
    # quick changes: the last one wins, and it comes up
    for mode in 'comfort', 'eco', 'dynamic', 'eco': tell(p, mode=mode, hour='', weather=''); p.wait(90)
    up(p, 'after quick changes', ['car/eco-dusk'], watch)
    p.told.clear()
    p.expect('the program knows that the pictures are there', stands[-1:], [1])

    # ---- the moving road ----
    p.expect('the road, while only still pictures are allowed', p.told, [])
    tell(p, mode='comfort', hour='day')
    up(p, 'comfort day', ['car/comfort-day'], watch)
    tell(p, scenery=2)
    p.expect('the road that is wanted', p.told, [('wantsRoad', 'comfort-day')])
    tell(p, roadThere='offroad-night')
    p.wait(300)
    p.expect('the sheets of another road', sheets(p), [])
    tell(p, roadThere='comfort-day')
    rolls = lambda: (scene := p.find('driving')) is not None and scene.property('rolls')
    until(p, 'the road rolls', rolls, 30, watch)
    p.expect('its sheets', sheets(p), sorted(f'run/comfort-day-{s}' for s in SHEETS))
    at = p.find('driving').property('metres')
    p.wait(2000)
    p.expect('metres in 2 s at 50 km/h, more than 5', p.find('driving').property('metres') - at > 5, True)
    p.shot('rolls-comfort-day')
    p.expect('the program knows that the road is there', stands[-1:], [2])
    scene = p.find('driving')
    at = scene.property('metres')
    scene.setProperty('last', scene.property('last') + 3600e3)          # as after the unit has set its clock back by an hour
    p.wait(300)
    p.expect('metres after the clock was set back, not less', scene.property('metres') >= at, True)
    tell(p, tyre1=2100, tyreRaw1=84, tyre3=2000, tyreRaw3=80)
    until(p, 'the car can be looked through', lambda: 'wheel/hot' in held(p) and all(held(p).values()), 20, watch)
    comes(p, 'the pressure on the road, the lowest of two', lambda: text_of(p, 'lowPressure'), '2.0')
    watch()
    p.shot('rolls-low')
    p.tap('openSheet'); p.wait(500); press(p, 'tabAppearance')        # the most that can be in memory: the road that rolls, the wheels behind the car, and the four cards
    until(p, 'the four roads over the one that rolls', lambda: 'run/eco-dusk-still' in held(p) and all(held(p).values()), 20, watch)
    p.tap('closeSheet')
    until(p, 'the sheet is gone', lambda: p.find('sheet') not in list(seen(p.root)), 5, watch)
    tell(p, tyre1=-1, tyreRaw1=-1, tyre3=-1, tyreRaw3=-1)
    p.told.clear()
    tell(p, mode='offroad', hour='night')
    p.expect('another road is wanted', (p.told[-1:], ahead[-1:]), ([('wantsRoad', 'offroad-night')], ['offroad-night']))
    tell(p, roadThere='')
    up(p, 'off road at night', ['car/offroad-night'], watch)
    p.expect('no sheets until the program has them', sheets(p), [])
    tell(p, roadThere='offroad-night')
    until(p, 'the other road rolls', rolls, 30, watch)
    tell(p, scenery=1)
    p.expect('back to still pictures', (sheets(p), cars(p), p.told[-1]), ([], ['car/offroad-night'], ('wantsRoad', '')))
    tell(p, scenery=2)
    until(p, 'the road rolls again', rolls, 30, watch)
    p.place(*HIDDEN)
    p.wait(100)
    p.expect('held behind another app', big(held(p)), {})
    p.expect('the program knows that they are gone', stands[-1:], [0])
    p.expect('the road behind another app, and that of the next drive', (p.told[-1], ahead[-1]), (('wantsRoad', ''), 'offroad-night'))
    p.place(*FULL)
    up(p, 'on the screen again', ['car/offroad-night'], watch)

    # the sky has a moon as soon as somebody says where it is
    tell(p, moonHeight=40, moonDirection=60, moonPhase=150, moonTilt=0)
    until(p, 'the moon', lambda: 'sky/moon' in held(p), 5, watch)
    print(f'      most in memory: {most[0] / 1e6:.0f} MB, with {most[1]}')
    if most[0] > 135e6: p.bad.append(f'{most[0] / 1e6:.0f} MB in memory at once: {most[1]}')

    tell(p, scenery=1); tell(p, scenery=0, speed=0)             # as host/scenery.c does from 85 % of the memory in use
    comes(p, 'pictures after the step back to none', lambda: big(held(p)), {})
    comes(p, 'the typeface after the step back to none', lambda: p.find('title').property('font').family().startswith('Saira'), False)

    here = {f'img/{f.name}' for f in (app.pkg / 'qml/img').glob('*.png') if f'img/{f.stem}' not in LISTED} | {n for n, road in LISTED.items() if not road}
    p.expect('pictures that nobody asks for', sorted(here - set(asked)), [])
    p.expect('sheets in the list', sorted((n, road) for n, road in LISTED.items() if road), sorted((f'run/{m}-{s}-{x}', f'{m}-{s}') for m in MODES for s in SCENES for x in SHEETS))


def page_torn(p):
    """What can go wrong unnoticed: a picture that cannot be had, for which the page gets a clear point, leaves dark words on the dark ground, or half of a scene there, or the page dark for ever;
    a road without one of its sheets moves with a hole in it."""
    from PySide6.QtGui import QColor
    ink = lambda: QColor(p.find('title').property('color')).name()
    shown = lambda: sorted({i.property('source').toString().removeprefix('image://glance/') for i in seen(p.root) if is_a(i, 'QQuickImage') and i.property('source').scheme() == 'image'})
    tell(p, **NOTHING); tell(p, scenery=1, speed=0, hour='day'); p.place(*FULL)
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving'), 25)
    up(p, 'parked by day', ['img/p-day'])
    p.expect('words before a pale sky', ink(), '#0c2032')
    tell(p, hour='night')
    up(p, 'parked at night', ['img/p-night'])
    p.refused.update(('img/p-day', 'run/comfort-dusk-bs0'))
    tell(p, hour='day')
    until(p, 'it comes up without its picture', lambda: p.find('stage').property('has') == 'parked day' and p.find('stage').property('up') == 1)
    p.expect('words before the plain ground', ink(), '#ffffff')
    p.expect('pictures that are seen of a scene without its main one', shown(), [])
    tell(p, hour='', speed=50, scenery=2)
    up(p, 'the road', ['car/comfort-dusk'])
    tell(p, roadThere='comfort-dusk')
    until(p, 'it gives the sheets up', lambda: p.find('driving').property('torn'))
    p.expect('the still road stays', (cars(p), sheets(p), p.find('driving').property('rolls'), 'run/comfort-dusk-still' in shown()), (['car/comfort-dusk'], [], False, True))
    p.refused.clear()


def page_fits(p):
    """What the unit's own typeface may do: words out of the frame, over each other, too small. And buttons that are too small for a finger."""
    wide = dict(tyre1=2600, tyre2=2575, tyre3=2700, tyre4=2650, tyreRaw1=104, tyreRaw2=103, tyreRaw3=108, tyreRaw4=106, range=1040, fuelNow=248, fuelAverage=108, heading=225, outside=-18, coolant=104, gearbox=112, turbo=-40)
    missing = dict(stillsHave=3180, stillsAll=10551, packsSays=REFUSED)
    states = {'nothing known': {}, 'needs a baseline': dict(speed=0, partsState=1), 'parked': dict(wide, speed=0, partsState=2),
              'low and open': dict(wide, speed=0, tyre2=2100, tyreRaw2=84, partsState=2, partsOpen=0b1111111111), 'one open': dict(wide, speed=0, partsState=2, partsOpen=0b0000000010),
              'drives with that': dict(wide, speed=188, tyre2=2100, tyreRaw2=84, partsState=2, partsOpen=0b1111111111),
              'pictures missing': dict(wide, **missing, speed=0, partsState=2), 'pictures missing, drives': dict(wide, **missing, speed=188), 'no pictures taken': dict(wide, speed=0, partsState=2, picturesTaken=0),
              **{f'drives, {m}': dict(wide, speed=188, mode=m) for m in MODES}, **{f'drives after 30 km, {m}': dict(wide, speed=188, mode=m) for m in ('comfort', 'eco')}, 'race, turbo not known': dict(wide, speed=188, mode='dynamic', turbo=-1000), 'race, nothing known': dict(speed=188, mode='dynamic')}
    for scenery in 0, 1:
        tell(p, scenery=scenery, speed=0, partsState=2)
        comes(p, f'the typeface, scenery {scenery}', lambda: p.find('title').property('font').family().startswith('Saira'), scenery == 1)
        for what, values in states.items():
            tell(p, **NOTHING); p.find('car').setProperty('uses', [])
            for n in range(30 if 'after 30 km' in what else 0): tell(p, fuelNow=60 + n)
            tell(p, **values)
            stage = p.find('stage')
            for place in FULL, TILE:
                p.place(*place)
                until(p, f'it is up, {what}', lambda: stage.property('has') == stage.property('wanted') and stage.property('up') == scenery)
                p.wait(700)                                     # the numbers come in
                fits(p, f'{what}, {"tile" if place is TILE else "full"}, {"Saira" if scenery else "the own typeface"}')
                if what == 'pictures missing': p.expect(f'the lines of the longest reason, {"tile" if place is TILE else "full"}, scenery {scenery}', p.find('missingReason').property('lineCount'), 1)
                p.shot(f'fits-{scenery}-{what.replace(" ", "-").replace(",", "")}-{"tile" if place is TILE else "full"}')
            if values.get('speed') == 188:
                tell(p, speed=0)
                p.find('car').setProperty('driving', False)


def page_pale(p):
    """What can go wrong unnoticed: words that cannot be read on one of the pictures. Each scene, on the full screen and in the tile, and each page of the sheet."""
    known = dict(tyre1=2600, tyre2=2575, tyre3=2700, tyre4=2650, tyreRaw1=104, tyreRaw2=103, tyreRaw3=108, tyreRaw4=106, range=430, fuelNow=74, fuelAverage=86, heading=42, outside=12, coolant=91, gearbox=84, partsState=2)
    when = lambda scene: dict(hour={'day': 'day', 'dusk': '', 'night': 'night'}.get(scene, 'day' if scene.endswith('day') else 'night'), weather=re.sub('day|night|dusk', '', scene))
    def look(what, pictures):
        for place in FULL, TILE:
            p.place(*place)
            if place is FULL: up(p, what, pictures)
            else: until(p, f'its pictures in the tile, {what}', lambda: all(held(p).values()))
            p.wait(1100)                                        # the headline and the numbers come in
            shown = p.shot(f'pale-{what.replace(" ", "-").replace(",", "")}-{"tile" if place is TILE else "full"}')
            if len({shown.pixelColor(x, 700).name() for x in range(30, 740, 10)}) < 8: p.bad.append(f'{what}: the picture is not in what is measured')
            pale(p, f'{what}, {"tile" if place is TILE else "full"}')
    tell(p, **NOTHING); tell(p, **known, scenery=1, speed=0)
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving'), 25)
    for scene in SCENES:
        tell(p, **when(scene), partsOpen=0)
        look(f'parked {scene}', [f'img/p-{scene}'])
        tell(p, partsOpen=0b1000010010)
        look(f'open {scene}', [f'img/above/{"snow" if scene.startswith("snow") else "floor"}'])
    tell(p, partsOpen=0)
    for corner in range(4):
        tell(p, **{f'tyre{n}': 2600 for n in range(1, 5)}, **{f'tyreRaw{n}': 104 for n in range(1, 5)})
        tell(p, **{f'tyre{corner + 1}': 2100, f'tyreRaw{corner + 1}': 84})
        look(f'low {corner}', [f'img/low-{corner}'])
    tell(p, **known)
    tell(p, **{f'{n}Says': 'It comes' for n in ('live', 'more', 'settings', 'position', 'motion', 'weather', 'shut', 'mark')})
    p.tap('openTileSheet')                                      # look() ends in the tile
    p.shot('pale-sheet-of-the-tile')
    pale(p, 'the sheet of the tile')
    p.tap('closeTileSheet')
    tell(p, fuelNow=91); tell(p, fuelNow=74)                    # two kilometres: the row has the bars
    for turbo in 60, -1000:                                     # the ring has the turbo, or the fuel use
        tell(p, speed=50, turbo=turbo)
        for mode in MODES:
            for scene in SCENES if turbo == 60 else ('day', 'snowday'):
                tell(p, mode=mode, **when(scene))
                look(f'{mode} {scene}{"" if turbo == 60 else ", no turbo"}', [f'car/{mode}-{scene}'])
    p.place(*FULL)
    p.tap('openSheet')
    until(p, 'the sheet is up', lambda: p.find('sheet').property('y') == 0)
    for tab in 'Overview', 'Appearance', 'Diagnostics', 'Profile':
        press(p, f'tab{tab}')
        p.wait(1500)
        p.shot(f'pale-{tab.lower()}')
        pale(p, tab)
    p.tap('closeSheet')


def page_profile(p):
    """What can go wrong unnoticed: an arrow changes another choice than its own, or keeps a trim of the model before; a number stands beside the name of another one; a long name lies over its neighbour."""
    p.place(*FULL)
    tell(p, scenery=1, speed=0, partsState=2, profileSays='Partial reading', modelYear=2020, vehicleType=42, propulsionCode=3, gearboxCode=5, unitCode=4, audioCode=7, steeringCode=1, instrumentCode=2, hudCode=0, telematicsCode=255)
    p.tap('openSheet')
    until(p, 'profile sheet', lambda: p.find('sheet').property('y') == 0)
    press(p, 'tabProfile')
    until(p, 'profile loaded', lambda: p.find('vehicleProfile') is not None, 2)
    p.wait(300)
    fits(p, 'vehicle profile')
    p.expect('the numbers', {i.parentItem().childItems()[0].property('text'): i.property('text') for i in seen(p.root) if i.objectName().startswith('profileValue')},
             {'Model year': '2020', 'Vehicle type': '42', 'Engine': '\u2013', 'Propulsion': '3', 'Gearbox': '5', 'Head unit': '4', 'Audio': '7', 'Steering': '1', 'Driver display': '2', 'Head-up display': '0', 'Telematics': '255'})
    p.told.clear()
    press(p, 'nextModel')
    tell(p, modelIndex=1, trimIndex=1)
    press(p, 'nextTrim')
    tell(p, trimIndex=2)
    press(p, 'prevPaint')
    p.expect('profile selections', p.told, [('wantsProfile', 1, 0), ('wantsProfile', 1, 2), ('wantsPaint', len(p.get('finishes').toVariant()) - 1)])
    p.shot('vehicle-profile')
    tell(p, modelIndex=9, trimIndex=6, profileSaved=0, profileSays='Left out: the app ended while asking it')
    p.wait(250)
    fits(p, 'profile with long labels')
    press(p, 'nextModel')
    p.expect('reset trim on model change', p.told[-1:], [('wantsProfile', 0, 0)])
    p.tap('closeSheet')
    until(p, 'profile closed', lambda: not p.find('sheet').isVisible())


def page(*parts):
    """qml/ in the PC's Qt 6. Each part says what it is for: what could go wrong there without anybody noticing"""
    p = app.page()
    if p.bad: return p.result()
    gives_pictures(p)
    p.hear('marked', 'allShut', 'wantsLook', 'wantsPaint', 'wantsProfile', 'wantsRoad')
    im = p.shot('tile-unknown')
    p.outside(im, (4, 600), (300, 315), (300, 900))
    p.expect('inside the tile', im.pixelColor(12, 890).name(), '#0b0f14')
    for part in parts: part(p)
    p.expect('pictures that are not in the list', sorted(p.unlisted), [])
    return p.result()


PAGES = {'page-drives': (page_words, page_maths, page_drives, page_sheet, page_tabs, page_guide), 'page-fits': (page_fits,), 'page-pale': (page_pale,), 'page-pictures': (page_pictures,), 'page-tile': (page_torn, page_profile, page_tile, page_touch)}


def page_apart(name):
    """that part of PAGES in a program of its own, for Qt wants the first thread of one, and with a package of its own"""
    pkg = app.out / f'{name}-package'                           # the same path in every run: Qt keeps the compiled page of each path
    shutil.copytree(app.pkg, pkg, copy_function=os.link)
    try: p = subprocess.run([sys.executable, __file__, str(pkg), str(app.out / name), 'page', f'here:{name}'], capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired: return ['it hangs']
    finally: shutil.rmtree(pkg)
    said = p.stdout.splitlines()
    if p.returncode or f'PASS  {name}' not in said: return [f'exit code {p.returncode}', p.stdout + p.stderr]
    said.remove(f'PASS  {name}')
    print(*said, p.stderr, sep='\n', end='', flush=True)
    return []


JOBS = {'gap': gap, 'hung': hung, 'scenery-memory': scenery_memory, 'scenery': scenery, 'scenery-road': scenery_road, 'scenery-packs': scenery_packs, 'leftovers': leftovers, 'skipped': skipped, 'private': private, 'weather-none': weather_none, 'weather-again': weather_again, 'weather-ended': weather_ended, 'weather-firewall': weather_firewall, 'weather-quiet': weather_quiet, 'weather': weather, 'decode': decode, 'heading': heading, 'told': told, 'sky': sky, 'qml': qml, 'weather-parse': lambda: own_test('weather_answer'), 'moon': lambda: own_test('moon'), 'absent': absent, 'odd': odd, 'other-unit': other_unit, 'killed': killed, 'mark': mark, 'touches': touches,
                        'position': position, 'motion': motion, 'disk': disk, 'shut': shut, 'look': look, 'paint': paint, 'profile': profile, 'pictures': pictures, 'pictures-broken': pictures_broken, 'packs': packs, 'packs-refused': packs_refused, 'packs-ended': packs_ended, 'packs-damaged': packs_damaged, 'packs-stick': packs_stick, 'provider': provider}
here = [n for n in PAGES if app.only == ['page', f'here:{n}']]       # page_apart asks for one like this
if here: app.report({n: page(*PAGES[n]) for n in here})
JOBS.update({n: lambda n=n: page_apart(n) for n in PAGES})
JOBS = {n: job for n, job in JOBS.items() if not app.only or n in app.only or n in PAGES and 'page' in app.only}
with ThreadPoolExecutor(len(JOBS) + 1) as pool:
    usual = pool.submit(app.usual)
    waiting = {n: pool.submit(job) for n, job in JOBS.items()}
    results = {n: w.result() for n, w in waiting.items()} | usual.result()
results.update({n: ['no part has this name'] for n in app.only if n not in results and n != 'page'})
app.report(results)
