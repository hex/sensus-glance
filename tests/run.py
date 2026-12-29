#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs the built program in the kit's simulator with a car (car_sim.py), and qml/ in the PC's Qt 6 with a stand-in for the program.

  run.py package-folder/ output-folder/ [part...]

kit/sim/ihu_app.py has the helpers and says what this cannot show."""
import ctypes
import math
import os
import random
import re
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOUR_UNKNOWN, HOUR_DAY, HOUR_NIGHT = 0, 1, 2                     # host/decode.h
KIT = Path(os.environ.get('KIT') or HERE.parent / 'kit')
sys.path.insert(0, str(KIT / 'sim'))
import ihu_app  # noqa: E402
import ihu_logs  # noqa: E402
import ihu_loop  # noqa: E402
import ihu_trouble  # noqa: E402

for part in (ihu_app, ihu_logs, ihu_loop, ihu_trouble): part.SIM = HERE / 'car_sim.py'      # the kit's checks run with a car too
app = ihu_app.App(sys.argv[1], sys.argv[2], sys.argv[3:])


def unlike(what, got, want): return [] if got == want else [f'{what}: {got!r}, not {want!r}']


def live(units=(0, 0, 0), distance=750, hour=0):
    """the 40 bytes of GetInfo"""
    return struct.pack('<ib4B3x7i', 2, hour, 1, 1, 1, 1, *units, 97, 33, 506, distance)


def built_here(name):
    """host/<name>.c, which knows no Windows, built for this computer -> (the library, what is wrong)"""
    lib = app.out / f'{name}.so'
    p = subprocess.run(['clang', '-shared', '-fPIC', '-Wall', '-Werror', '-o', str(lib), str(HERE.parent / f'host/{name}.c')], capture_output=True, text=True)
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
    return (unlike('tyres 104, 255, 39, 161', tyres(104, 255, 39, 161), [(1, 2600), (0, 0), (0, 0), (0, 0)])
            + unlike('tyres 40, 160, 103, 108', tyres(40, 160, 103, 108), [(1, 1000), (1, 4000), (1, 2575), (1, 2700)])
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
            + unlike('hour of 1, 0, -1, 2', [hour(b) for b in (1, 0, -1, 2)], [HOUR_NIGHT, HOUR_DAY, HOUR_UNKNOWN, HOUR_UNKNOWN])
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


def gets(log, name):
    """what the page is told of one property, one after the other, the same again left out"""
    told = re.findall(rf'^sim: main\.qml gets {name} ?(.*)$', log, re.M)
    return [t for i, t in enumerate(told) if not i or t != told[i - 1]]


def lacks(log, *texts): return [f'no {t!r} in the log' for t in texts if t not in log]


def marks(name): return [f.name for f in app.data(name).glob('asking-*')]


def skipped():
    """what ended the app is left out from then on, the rest is still read, and another version tries it again"""
    log, bad, _ = app.unit('skipped', '--ends live --exit-after 4')
    bad += lacks(log, 'sim: live ends the app')
    log, more, _ = app.unit('skipped', '--ends live --exit-after 4')
    bad += more + ['LIVE is asked again'] * ('sim: live ends the app' in log)
    bad += lacks(log, '[live] Left out: the app ended while asking it', 'main.qml gets liveSays Left out: the app ended while asking it', '[more] Works', '[settings] tyres 104 105 103 106 fuel 90 97')
    mark = app.data('skipped') / 'asking-live'
    bad += unlike('the mark', mark.exists() and mark.read_bytes(), b'0.1.0-beta')
    mark.write_bytes(b'0.0.9')
    log, more, _ = app.unit('skipped', '--drive=50.1,20.1,50,90 --exit-after 4')
    bad += more + lacks(log, '[live] Works') + ['the mark is left'] * mark.exists()
    # the position can only end the app in its call back, long after it was asked for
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
                       '[live] 64 bytes: 02 00 00 00 00 01 01 01 01', '[settings] Works', '--exit-after reached')


def other_unit():
    """on another unit than a 3.2 none of the car's functions is called"""
    asked = 'sim: the car is asked: '
    log, bad, _ = app.unit('other-unit-control', '--exit-after 4')
    bad += unlike('functions called on a 3.2', len(set(ln for ln in log.splitlines() if ln.startswith(asked))), 13)
    log, more, _ = app.unit('other-unit', '--unit 3.0 --exit-after 4')
    return bad + more + [ln for ln in log.splitlines() if ln.startswith(asked)] + lacks(log, 'main.qml gets liveSays Not asked: this is not an IHU 3.2')


def mark():
    """a mark's line has the raw values of that moment, not those of the last question, and is on the stick at once; all that was shut is the baseline"""
    now = {'live': '01000000ff010201010000000000000000000000000000006200000022000000fa000000e4020000', 'more': '0101010101010101010100000000', 'settings': '676967ff5b00000061000000'}
    then = ' '.join(f'--then 3.5,{what},{raw}' for what, raw in now.items())
    log, bad, root = app.unit('mark', f'--signal 2,allShut {then} --signal 3.5,marked,Door --signal 4,marked,Other --exit-after 6')
    stick = next(iter((root / 'UH1').glob('CarData.log')), None)
    lines = [ln for ln in (stick.read_text() if stick else '').splitlines() if '[mark]' in ln]
    want = r'\[\d+\] \[mark\] 1 Door at \d\d:\d\d:\d\d UTC: live 0:1 4:-1 5:1 2 1 1 9:0 0 0 12:0 0 0 24:98 34 250 740; more 0:1 1 1 1 1 5:1 1 1 1 9:1 10:0 0 0 0; settings tyres 103 105 103 255 fuel 91 97'
    if len(lines) != 2 or not re.fullmatch(want, lines[0]) or '[mark] 2 Other at ' not in lines[1]: bad.append(f'the marks on the stick are {lines}')
    if not re.search(r'main\.qml gets markSays Mark 1: Door, \d\d:\d\d:\d\d UTC', log): bad.append('the page is not told of the mark')
    shut = app.data('mark') / 'shut'
    bad += unlike('data/shut', shut.exists() and shut.read_bytes(), bytes([2, 1, 1, 1, 1, 1, 1, 1, 1, 1]))
    bad += unlike('fuel now and on average', [gets(log, 'fuelNow'), gets(log, 'fuelAverage')], [['-1', '90', '91'], ['-1', '97']]) + unlike('the hour', gets(log, 'hour'), ['', 'day', ''])
    order = [t for t in re.findall(r'main\.qml gets (parts\w+ \d+)', log)]
    told = [t for i, t in enumerate(order) if t not in order[:i]]
    return bad + unlike('the parts on the page', told, ['partsState 0', 'partsOpen 0', 'partsState 1', 'partsState 2', 'partsOpen 1'])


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
    clock = r'^ *\d+\.\d{3} |^\[\d+\] |\d{4}-\d\d-\d\d|\d\d:\d\d:\d\d UTC|\d+ s after the unit started|(?<=gets speed )-?\d+|(?<=gets heading )-?\d+'
    return {re.sub(clock, '#', ln) for ln in text.splitlines() if not re.search(r'\] asking took \d+ ms$', ln)}


def private():
    """the position is nowhere, in no form, while the speed that is worked out from it is right. The same drive from another place leaves the same lines"""
    lat, lon = random.uniform(35, 65) * random.choice((1, -1)), random.uniform(20, 170) * random.choice((1, -1))
    kmh, heading = random.randint(40, 130), random.uniform(0, 360)
    elsewhere = -math.copysign((abs(lat) - 20) % 30 + 35, lat), -math.copysign((abs(lon) + 55) % 150 + 20, lon)      # 15 and 75 degrees away, in the other halves of the world
    bad, lines = [], []
    for name, (lat, lon) in ('private', (lat, lon)), ('private-elsewhere', elsewhere):
        log, more, root = app.unit(name, f'--drive={lat:.7f},{lon:.7f},{kmh},{heading:.1f} --signal 8,marked,Door --exit-after 14')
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
        if not (app.data(name) / 'alive').exists() or not list(root.rglob('CarData.log')): bad.append('there are no files to look through')
        page = '\n'.join(ln for ln in log.splitlines() if 'main.qml gets' in ln)
        lines.append(set().union(*map(placeless, [page, *texts[1:]])))      # what the app wrote, without the simulator's own lines
    # a number in a form that nobody thought of is still another number from another place
    return bad + [f'only from one of the two places: {t}' for t in sorted(lines[0] ^ lines[1])]


def position():
    """when the app is closed, nobody waits for the position and its mark is gone; when the positions stop, so does the speed"""
    log, bad, _ = app.unit('position-closed', '--close-at 3')
    bad += lacks(log, '[position] Asked, nothing yet', 'sim: nobody waits for the position') + [f'{m} is left after the app was closed' for m in marks('position-closed')]
    log, more, _ = app.unit('position-stops', '--drive=50.1,20.1,90,45 --fixes 6 --exit-after 14')
    bad += more + unlike('the speeds and headings, the last of them after the positions stopped', [gets(log, 'speed'), gets(log, 'heading')], [['90', '-1'], ['45', '-1']])
    log, more, _ = app.unit('position-slow', '--drive=50.1,20.1,4,45 --exit-after 8')
    return bad + more + unlike('the speeds and headings at 4 km/h', [gets(log, 'speed'), gets(log, 'heading')], [['4'], []])


def hung():
    """a call of the car that never comes back: after 30 s the app ends itself, the stick has the reason, and the next run leaves that source out.
    Qt's thread standing still for as long with no call open is the unit's doing, and the app goes on"""
    log, bad, root = app.unit('hung', '--slow 0,100 --exit-after 40')
    bad = [b for b in bad if b != 'exit code 3'] + ['the app did not end itself'] * ('exit code 3' not in bad)
    stick = ''.join(f.read_text() for f in (root / 'UH1').glob('CarData.log'))
    bad += lacks(stick, '[alive] A call of the car has not come back for 30 s: the app ends') + unlike('the mark', marks('hung'), ['asking-live'])
    log, more, _ = app.unit('hung', '--exit-after 4')
    bad += more + lacks(log, '[live] Left out: the app ended while asking it', '[more] Works')
    log, more, _ = app.unit('hung-not', '--stalls 3,35 --exit-after 42')
    said = [t for t in lines_with(log, '[alive]') if 'after the unit started' not in t]
    if len(said) != 2 or said[0] != "The window's thread has been still for 3 s" or not re.fullmatch(r"The window's thread goes on, after 3[56] s", said[1]): more.append(f'the window was held: {said}')
    return bad + more + lacks(log, '--exit-after reached')


def disk():
    """a disk that takes no mark: none of the car's functions is called, and each source tries its mark once and leaves nothing of it.
    A disk that does not delete a mark at first: the mark goes later, so that the next run asks that source again"""
    log, bad, _ = app.unit('full-disk', '--fail full --exit-after 4')
    bad += [ln for ln in log.splitlines() if ln.startswith('sim: the car is asked: ')] + [f'{m} is left' for m in marks('full-disk')]
    bad += unlike('the marks that were tried', lines_with(log, 'sim: a mark is put: '), ['asking-live', 'asking-more', 'asking-settings', 'asking-position'])
    bad += lacks(log, *(f'main.qml gets {s}Says Not asked: the disk takes no mark' for s in ('live', 'more', 'settings', 'position')), '--exit-after reached')
    log, more, _ = app.unit('stuck-marks', '--drive=50.1,20.1,50,90 --marks-stay 3 --exit-after 6')
    return bad + more + lacks(log, '[live] Works', '[position] It comes') + [f'{m} is left' for m in marks('stuck-marks')]


STANDS = '--drive=50.1,20.1,0,90'                               # the speed is known, and 0, some three seconds after the start


def engine():
    """a tap asks the engine once: the pressure is on the page and in the log, and the mark is on the disk before the connection and gone after it"""
    log, bad, _ = app.unit('engine', f'{STANDS} --signal 6,askGateway --exit-after 12')
    bad += lacks(log, 'main.qml gets gatewaySays Manifold pressure 101 kPa, absolute', 'sim: connections to the gateway: 1')
    numbers = [t for t in lines_with(log, '[gateway]') if t.startswith('state ')]
    if len(numbers) != 1 or not re.fullmatch(r'state 7, error 0, code 0x62, kPa 101, \d+ ms', numbers[0]): bad.append(f'the numbers in the log are {numbers}')
    if not 0 <= log.find('sim: a mark is put: asking-gateway') < log.find('sim: gateway sent'): bad.append('no mark before the connection')
    return bad + [f'{m} is left' for m in marks('engine')]


def engine_blocked():
    """the unit's firewall refuses the connection: the page and the log have its error, and the firewall is left as it is"""
    log, bad, _ = app.unit('engine-blocked', f'{STANDS} --gateway blocked --signal 6,askGateway --exit-after 12')
    bad += lacks(log, 'main.qml gets gatewaySays Blocked by the unit, error 10013', '[gateway] state 1, error 10013, code -, kPa -, ', 'sim: gateway closed=True firewall_attempted=False')
    return bad + [f'{m} is left' for m in marks('engine-blocked')]


def engine_parked():
    """no connection while the car moves, and none while nobody knows whether it does"""
    bad = []
    for name, drive, why in ('engine-moving', '--drive=50.1,20.1,50,90', 'the car is moving'), ('engine-unknown', '', 'unknown if the car is parked'):
        log, more, _ = app.unit(name, f'{drive} --signal 6,askGateway --exit-after 9')
        bad += more + lacks(log, f'main.qml gets gatewaySays Not asked: {why}', f'[gateway] Not asked: {why}', 'sim: connections to the gateway: 0')
    return bad


def engine_ended():
    """the app ended while the engine was asked: the next run leaves that out and says so, whoever taps"""
    log, bad, _ = app.unit('engine-ended', f'{STANDS} --ends gateway --signal 6,askGateway --exit-after 12')
    bad += lacks(log, 'sim: gateway ends the app') + unlike('the marks', marks('engine-ended'), ['asking-gateway'])
    log, more, _ = app.unit('engine-ended', f'{STANDS} --signal 6,askGateway --exit-after 9')
    return bad + more + lacks(log, '[gateway] Left out: the app ended while asking it', 'main.qml gets gatewaySays Left out: the app ended while asking it', 'sim: connections to the gateway: 0')


def page():
    """what is known, not known and open, in the tile and on the full screen; what the buttons tell the program; pictures of all of it"""
    p = app.page()
    if p.bad: return p.result()
    p.hear('marked', 'allShut', 'askGateway')
    none, marks = '\u2013', ('Door', 'Window', 'Tailgate', 'Gear', 'Lights', 'Other')
    def shows(where, what, **want):
        for name, text in want.items():
            thing = p.find(where + name)
            p.expect(f'{where}{name}, {what}', thing and thing.property('value'), text)
    def tell(**values):
        for name, v in values.items():
            if p.get(name) is None: p.bad.append(f'main.qml has no property {name}')
            p.set(name, v)
    full = lambda: p.place(10, 56, 748, 856, 1)

    im = p.shot('tile-unknown')
    p.outside(im, (4, 600), (300, 315), (300, 900))
    p.expect('inside the tile', im.pixelColor(12, 890).name(), '#181818')
    shows('tile', 'at first', Tyre1=none, Tyre4=none, Range=none, Open=none)
    full()
    shows('full', 'at first', Tyre1=none, Raw1=none, Range=none, Speed=none, Open=none, Mark='')
    p.shot('full-unknown')

    tell(tyre1=2600, tyre2=2575, tyre3=-1, tyre4=1000, tyreRaw1=104, tyreRaw2=103, tyreRaw3=255, tyreRaw4=40, range=750, speed=0, partsState=1,
         liveSays='Works', moreSays='Works', settingsSays='Works', positionSays='It comes', gatewaySays='Manifold pressure 101 kPa, absolute', liveRaw='0:2 4:0 5:1 1 1 1 9:0 0 0 12:0 0 0 24:97 33 506 750', moreRaw='0:2 1 1 1 1 5:1 1 1 1 9:1 10:0 0 0 0',
         beforeSays='The run before ended without a word: hidden, 1610 s after the unit started, 2026-12-28 14:02:31 UTC')
    shows('full', 'known', Tyre1='2.60', Tyre2='2.58', Tyre3=none, Tyre4='1.00', Raw1='104', Raw3='255', Range='750', Speed='0', Open='First tap All is shut now, when all is shut')
    shows('full', 'known', Live='Works', Position='It comes', Gateway='Manifold pressure 101 kPa, absolute', LiveRaw=p.get('liveRaw'), MoreRaw=p.get('moreRaw'), Before=p.get('beforeSays'))
    p.shot('full-needs-shut')
    for name in ('allShut', 'askGateway', *('mark' + m for m in marks)):
        p.tap(name)
        if p.find(name) and p.find(name).property('height') < 90: p.bad.append(f'{name} is lower than 90 pixels')
    p.expect('told to the program', p.told, [('allShut',), ('askGateway',), *(('marked', m) for m in marks)])
    tell(partsState=2, partsOpen=0b1000010001, markSays='Mark 6: Other, 14:12:05 UTC', shutSays='Kept at 14:02:31 UTC')
    shows('full', 'open', Open='Door 1, Tailgate, Roof', Mark='Mark 6: Other, 14:12:05 UTC', Shut='Kept at 14:02:31 UTC')
    p.shot('full')

    p.place(8, 499, 748, 397, 0)
    shows('tile', 'open', Tyre1='2.60', Tyre2='2.58', Tyre3=none, Range='750', Open='Door 1, Tailgate, Roof')
    p.shot('tile-open')
    tell(partsOpen=0)
    shows('tile', 'shut', Open='All shut')
    p.shot('tile')
    tell(partsState=1)
    shows('tile', 'without a baseline', Open='First tap All is shut now, on the full screen')
    p.told.clear()
    p.tap('fullScreen')
    p.expect('told to the program', p.told, [('wantsFullScreen',)])
    return p.result()


# the parts that take a minute and more begin first, so that the others run beside them
results = app.together({'gap': gap, 'hung': hung, 'skipped': skipped, 'private': private, 'decode': decode, 'heading': heading, 'absent': absent, 'odd': odd, 'other-unit': other_unit, 'killed': killed, 'mark': mark,
                        'position': position, 'disk': disk, 'shut': shut, 'look': look,
                        'engine': engine, 'engine-blocked': engine_blocked, 'engine-parked': engine_parked, 'engine-ended': engine_ended})
results.update(app.usual())
if not app.only or 'page' in app.only: results['page'] = page()     # last and here: Qt wants the first thread
app.report(results)
