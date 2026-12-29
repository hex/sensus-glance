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
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = Path(os.environ.get('KIT') or HERE.parent / 'kit')
sys.path.insert(0, str(KIT / 'sim'))
import ihu_app  # noqa: E402
import ihu_logs  # noqa: E402
import ihu_loop  # noqa: E402
import ihu_trouble  # noqa: E402

for part in (ihu_app, ihu_logs, ihu_loop, ihu_trouble): part.SIM = HERE / 'car_sim.py'      # the kit's checks run with a car too
app = ihu_app.App(sys.argv[1], sys.argv[2], sys.argv[3:])


def unlike(what, got, want): return [] if got == want else [f'{what}: {got!r}, not {want!r}']


def live(units=(0, 0, 0), distance=750):
    """the 40 bytes of GetInfo"""
    return struct.pack('<ib4B3x7i', 2, 0, 1, 1, 1, 1, *units, 97, 33, 506, distance)


def decode():
    """host/decode.c, built for this computer: what the raw bytes mean"""
    pair = ctypes.c_int * 2                                         # known, value
    class Blocks(ctypes.Structure): _fields_ = [(n, ctypes.c_char_p) for n in ('live', 'more', 'tyres', 'shut')]
    class Snapshot(ctypes.Structure): _fields_ = [('tyre', pair * 4), ('range', pair), ('part', ctypes.c_int * 10)]
    lib = app.out / 'decode.so'
    p = subprocess.run(['clang', '-shared', '-fPIC', '-Wall', '-Werror', '-o', str(lib), str(HERE.parent / 'host/decode.c')], capture_output=True, text=True)
    if p.returncode: return [p.stderr]
    def of(**blocks):
        s = Snapshot()
        ctypes.CDLL(str(lib)).decode(ctypes.byref(Blocks(**blocks)), ctypes.byref(s))
        return [tuple(t) for t in s.tyre], tuple(s.range), list(s.part)
    tyres = lambda *raw: of(tyres=bytes(raw))[0]
    distance = lambda *units: of(live=live(units))[1]
    parts = lambda more, shut: of(more=bytes(more), shut=shut and bytes(shut))[2]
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
            + unlike('nothing is given', of(), ([(0, 0)] * 4, (0, 0), [unknown] * 10)))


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
    clock = r'^ *\d+\.\d{3} |^\[\d+\] |\d{4}-\d\d-\d\d|\d\d:\d\d:\d\d UTC|\d+ s after the unit started|(?<=gets speed )-?\d+'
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
                found = betrays(texts[-1]) + re.findall('speed|km/h', texts[-1])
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
    speeds = [int(n) for n in re.findall(r'main\.qml gets speed (-?\d+)', log)]
    return bad + more + unlike('the speeds, the last of them after the positions stopped', speeds, [90, -1])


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


def held(p):
    """{picture: bytes} that the page has loaded or is loading: 4 bytes a point, a picture once however many items show it"""
    found = {}
    for i in items(p.root):
        source = i.property('source') if is_a(i, 'QQuickImage') else None
        if source is not None and source.toString():
            size = i.property('sourceSize')
            found[source.toString().rsplit('/qml/', 1)[-1].rsplit('/road/', 1)[-1]] = size.width() * size.height() * 4
    return found


def big(pictures): return {n: b for n, b in pictures.items() if not n.startswith('img/i-') and n not in ICONS}


ICONS = {f'img/{n}{end}.png' for n in ('mark', 'more', 'close') for end in ('', '-l')}
MODES, SCENES = ('comfort', 'eco', 'dynamic', 'offroad'), ('day', 'dusk', 'night', 'rainday', 'rainnight', 'snowday', 'snownight')
SHEETS = ('a', 'b', 'as0', 'as1', 'bs0', 'bs1')                 # of one road
NOTHING = dict(tyre1=-1, tyre2=-1, tyre3=-1, tyre4=-1, tyreRaw1=-1, tyreRaw2=-1, tyreRaw3=-1, tyreRaw4=-1, range=-1, speed=-1, fuelNow=-1, fuelAverage=-1, heading=-1,
               outside=-100, turbo=-1000, coolant=-1000, gearbox=-1000, lamps=-1, mode='comfort', hour='', weather='', partsState=0, partsOpen=0)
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


def page_words(p):
    """What can go wrong unnoticed: "All closed" or "Parked" when nobody knows that; a tyre without a value that reads as low, or a low one that is passed over;
    a value of 0 or below taken for an unknown one; a wrong corner; a row for what no source gives; the first number of a mode missing from the tile."""
    def says(what, title, second, **values):
        tell(p, **NOTHING); tell(p, **values)
        p.expect(f'title, {what}', text_of(p, 'title'), title)
        p.expect(f'second line, {what}', text_of(p, 'second'), second)
    p.place(*TILE)
    says('nothing known', 'Car Data', '')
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

    known = dict(tyre1=2600, tyre2=2575, tyre3=2700, tyre4=2650, tyreRaw1=104, tyreRaw2=103, tyreRaw3=108, tyreRaw4=106, range=430, fuelNow=74, fuelAverage=86, heading=42)
    engine = dict(outside=-1, coolant=91, gearbox=84, turbo=60)
    tell(p, **NOTHING); tell(p, **known, speed=0)
    comes(p, 'numbers in the tile, parked', lambda: numbers(p, 'fact'), [('Range', '430', ''), ('Tyres', '2.6', 'bar'), ('Fuel use', '8.6', 'l/100')])
    p.place(*FULL)
    touch(p, 'Tyres')
    comes(p, 'all tyres', lambda: numbers(p, 'fact'), [('Front left', '2.6', 'bar'), ('Front right', '2.6', 'bar'), ('Rear left', '2.7', 'bar'), ('Rear right', '2.6', 'bar')])
    touch(p, 'Rear left')
    comes(p, 'back to the numbers', lambda: [n[0] for n in numbers(p, 'fact')], ['Range', 'Tyres', 'Fuel use'])

    fuel, average, tyres, heading = ('Fuel now', '7.4', 'l/100'), ('Average', '8.6', 'l/100'), ('Tyres', '2.6', 'bar'), ('Heading', 'NE', '42°')
    coolant, gearbox, outside = ('Coolant', '91', '°C'), ('Gearbox', '84', '°C'), ('Outside', '\u22121', '°C')
    for mode, all_known, today, figure, figure_today in (
            ('comfort', [coolant, gearbox, outside, fuel], [fuel, average, tyres, heading], ('Turbo', '0.6', 'bar'), ('Now', '7.4', 'l/100')),
            ('eco', [average, outside, fuel, tyres], [average, fuel, tyres, heading], ('Now', '7.4', 'l/100'), ('Now', '7.4', 'l/100')),
            ('dynamic', [coolant, gearbox, fuel, average], [fuel, average, tyres], ('Turbo', '0.6', 'bar'), ('Average', '8.6', 'l/100')),
            ('offroad', [gearbox, coolant, tyres, outside], [tyres, heading, average], heading, heading)):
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
    p.expect('drives, nothing known', (numbers(p, 'fact'), numbers(p, 'figure'), text_of(p, 'range')), ([], [('Now', '\u2013', 'l/100')], '\u2013'))
    for what, values, want in (('turbo below the air outside', dict(turbo=-40), ('Turbo', '\u22120.4', 'bar')), ('north', dict(mode='offroad', heading=0), ('Heading', 'N', '0°')),
                               ('nearly north', dict(mode='offroad', heading=350), ('Heading', 'N', '350°')), ('no heading', dict(mode='offroad', heading=-1), ('Heading', '\u2013', ''))):
        tell(p, mode='comfort', turbo=-1000); tell(p, **values)
        p.expect(f'the one number, {what}', numbers(p, 'figure'), [want])
    tell(p, mode='comfort', partsState=2, partsOpen=0b10000, range=430)
    p.expect('drives with the tailgate open', (text_of(p, 'title'), text_of(p, 'second')), ('Tailgate open', '84 km/h, range 430'))


def page_drives(p):
    """What can go wrong unnoticed: the picture changes at a red light, or when the position is lost for a moment; it never comes back to the parked car."""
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
         liveSays='Works', moreSays='Works', settingsSays='Works', positionSays='It comes', gatewaySays='Manifold pressure 101 kPa, absolute', weatherSays='api.open-meteo.com not found, error 11001', liveRaw='0:2 4:0 5:1 1 1 1 9:0 0 0 12:0 0 0 24:97 33 506 750', moreRaw='0:2 1 1 1 1 5:1 1 1 1 9:1 10:0 0 0 0',
         beforeSays='The run before ended without a word: hidden, 1610 s after the unit started, 2026-12-28 14:02:31 UTC')
    shows('known', Tyre1='2.60', Tyre2='2.58', Tyre3=none, Tyre4='1.00', Raw1='104', Raw3='255', Range='750', Speed='0', Open='First tap All is shut now, when all is shut')
    shows('known', Live='Works', Position='It comes', Gateway='Manifold pressure 101 kPa, absolute', Weather='api.open-meteo.com not found, error 11001', LiveRaw=p.get('liveRaw'), MoreRaw=p.get('moreRaw'), Before=p.get('beforeSays'))
    p.shot('sheet-needs-shut')
    p.told.clear()
    for name in ('allShut', 'askGateway', *('mark' + m for m in marks), *('look' + n for n in looks)): p.tap(name)
    p.expect('told to the program', p.told, [('allShut',), ('askGateway',), *(('marked', m) for m in marks), *(('wantsLook', w) for w in looks.values())])
    p.expect('the look, until the program sets it', p.get('mode'), 'comfort')
    tell(p, partsState=2, partsOpen=0b1000010001, markSays='Mark 6: Other, 14:12:05 UTC', shutSays='Not kept: the car does not give the doors')
    shows('open', Open='Door 1, Tailgate, Roof', Mark='Mark 6: Other, 14:12:05 UTC', Shut='Not kept: the car does not give the doors')
    p.shot('sheet')
    fits(p, 'the sheet')
    p.tap('closeSheet')
    until(p, 'the sheet is gone', lambda: p.find('sheet') not in list(seen(p.root)))


def fits(p, what):
    """words out of the frame, over each other or too small, and buttons too small for a finger: what the unit's own typeface may do"""
    from PySide6.QtCore import QRectF
    frame, boxes = QRectF(p.get('placeX'), p.get('placeY') - p.get('banner'), p.get('placeWidth'), p.get('placeHeight') + p.get('banner')), []
    covered = p.find('sheet') in list(seen(p.root))
    for i in seen(p.find('sheet') if covered else p.root):
        if is_a(i, 'QQuickMouseArea') and min(i.width(), i.height()) < 90: p.bad.append(f'{what}: a button of {i.width():.0f} x {i.height():.0f}')
        if not is_a(i, 'QQuickText') or not i.property('text').strip(): continue
        size, base, lines = i.property('font').pixelSize(), i.property('baselineOffset'), i.property('lineCount')
        wide, high = i.property('contentWidth'), i.property('contentHeight')
        if size < 24: p.bad.append(f'{what}: {i.property("text")!r} is {size} px')
        box = i.mapRectToScene(QRectF(0, base - 0.72 * size, wide, 0.74 * size + (lines - 1) * high / lines))       # the capitals and digits, not the line's empty edges
        if not frame.contains(box): p.bad.append(f'{what}: {i.property("text")!r} is not inside: {box}')
        p.bad += [f'{what}: {i.property("text")!r} over {t!r}' for t, other in boxes if box.intersects(other)]
        boxes.append((i.property('text'), box))


# ---- the pictures ----

def cars(p): return sorted(n for n in held(p) if n.startswith('car/') and n != 'car/glass.png')
def sheets(p): return sorted(n for n in held(p) if n.endswith('.bmp'))


def up(p, what, pictures, watch=None):
    """the stage has come up with these main pictures: the car on the road, or that of the scene"""
    main = lambda: sorted(n for n in held(p) if re.match(r'car/\w+-|img/(p|low)-|img/above/(floor|snow)', n))
    until(p, f'it is up, {what}', lambda: p.find('stage').property('up') == 1 and main() == sorted(pictures), 30, watch)
    p.expect(f'pictures, {what}', main(), sorted(pictures))
    p.expect(f'not loaded, {what}', [n for n, size in held(p).items() if not size], [])


def unpack(p, road):
    """what host/scenery.c does: the six sheets as bitmaps. The page gets the path as on the unit, without file:"""
    from PySide6.QtGui import QImage
    folder = p.out.resolve() / 'road'
    folder.mkdir(exist_ok=True)
    for s in SHEETS:
        if not QImage(str(app.pkg / f'qml/run/{road}-{s}.jpg')).convertToFormat(QImage.Format_RGB888).save(str(folder / f'{road}-{s}.bmp')): p.bad.append(f'{road}-{s} does not unpack')
    return str(folder / road)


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
        roads = {n.rsplit('-', 1)[0] for n in now if n.endswith('.bmp')}
        if len(roads) > 1 or roads and scenes and {f'car/{r}.png' for r in roads} != scenes: p.bad.append(f'the road {roads} with {scenes}')
    tell(p, **NOTHING); tell(p, speed=0, scenery=0); p.place(*FULL)
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving'), 25)
    p.expect('pictures before any are allowed', big(held(p)), {})
    p.shot('full-plain')

    tell(p, scenery=1)
    for hour, weather, scene in ('day', '', 'day'), ('', '', 'dusk'), ('night', 'clear', 'night'), ('day', 'rain', 'rainday'), ('dusk', 'rain', 'rainnight'), ('day', 'snow', 'snowday'), ('night', 'snow', 'snownight'):
        tell(p, hour=hour, weather=weather)
        up(p, f'parked, {scene}', [f'img/p-{scene}.png'], watch)
        if scene == 'dusk': until(p, 'birds at dusk', lambda: 'sky/bird.png' in held(p), 8, watch)
        p.shot(f'parked-{scene}')
    tell(p, hour='', weather='', partsState=2)
    for corner in range(4):
        name = 'Front left', 'Front right', 'Rear left', 'Rear right'
        tell(p, tyre1=2600, tyre2=2600, tyre3=2600, tyre4=2600, tyreRaw1=104, tyreRaw2=104, tyreRaw3=104, tyreRaw4=104)
        tell(p, **{f'tyre{corner + 1}': 2100, f'tyreRaw{corner + 1}': 84})
        up(p, f'{name[corner]} low', [f'img/low-{corner}.png'], watch)
        comes(p, f'its pressure, {name[corner]}', lambda: text_of(p, 'lowPressure'), '2.1')
        p.expect(f'the others, {name[corner]}', [n[0] for n in numbers(p, 'fact')], [n for n in name if n != name[corner]])
        p.shot(f'low-{corner}')
    tell(p, tyre1=-1, tyre2=-1, tyre3=-1, tyre4=-1, tyreRaw1=-1, tyreRaw2=-1, tyreRaw3=-1, tyreRaw4=-1)
    for hour, weather, parts, ground in ('day', '', 0b1000011111, 'floor'), ('', '', 0b0111100000, 'floor'), ('day', 'snow', 0b0000010000, 'snow'), ('night', 'rain', 0b0000000100, 'floor'):
        tell(p, hour=hour, weather=weather, partsOpen=parts)
        up(p, f'open, {hour} {weather}', [f'img/above/{ground}.png'], watch)
        p.wait(2000)
        p.shot(f'above-{hour or "dusk"}-{weather or "clear"}')
    tell(p, partsOpen=0, hour='', weather='')
    up(p, 'shut again', ['img/p-dusk.png'], watch)

    tell(p, speed=50, turbo=60, coolant=91, gearbox=84, outside=12, fuelNow=74, fuelAverage=86, heading=42, range=430)
    for mode in MODES:
        for scene in SCENES:
            tell(p, mode=mode, hour={'day': 'day', 'dusk': '', 'night': 'night'}.get(scene, 'day' if scene.endswith('day') else 'night'), weather=re.sub('day|night|dusk', '', scene))
            up(p, f'{mode} {scene}', [f'car/{mode}-{scene}.png'], watch)
            p.shot(f'road-{mode}-{scene}')
        tell(p, outside=-1)                                     # from the second look on it is cold
    # quick changes: the last one wins, and it comes up
    for mode in 'comfort', 'eco', 'dynamic', 'eco': tell(p, mode=mode, hour='', weather=''); p.wait(90)
    up(p, 'after quick changes', ['car/eco-dusk.png'], watch)
    p.told.clear()

    # ---- the moving road ----
    p.expect('the road, while only still pictures are allowed', p.told, [])
    tell(p, mode='comfort', hour='day')
    up(p, 'comfort day', ['car/comfort-day.png'], watch)
    tell(p, scenery=2)
    p.expect('the road that is wanted', p.told, [('wantsRoad', 'comfort-day')])
    comfort, offroad = unpack(p, 'comfort-day'), unpack(p, 'offroad-night')
    tell(p, roadFiles=offroad)
    p.wait(300)
    p.expect("another road's files", sheets(p), [])
    tell(p, roadFiles=comfort)
    rolls = lambda: (scene := p.find('driving')) is not None and scene.property('rolls')
    until(p, 'the road rolls', rolls, 30, watch)
    p.expect('its sheets', sheets(p), sorted(f'comfort-day-{s}.bmp' for s in SHEETS))
    at = p.find('driving').property('metres')
    p.wait(2000)
    p.expect('metres in 2 s at 50 km/h, more than 5', p.find('driving').property('metres') - at > 5, True)
    p.shot('rolls-comfort-day')
    tell(p, tyre3=2000, tyreRaw3=80)
    until(p, 'the car can be looked through', lambda: 'wheel/hot.png' in held(p) and all(held(p).values()), 20, watch)
    comes(p, 'the pressure on the road', lambda: text_of(p, 'lowPressure'), '2.0')
    watch()
    p.shot('rolls-low')
    tell(p, tyre3=-1, tyreRaw3=-1)
    p.told.clear()
    tell(p, mode='offroad', hour='night')
    p.expect('another road is wanted', p.told[-1:], [('wantsRoad', 'offroad-night')])
    tell(p, roadFiles='')
    up(p, 'off road at night', ['car/offroad-night.png'], watch)
    p.expect('no sheets until they are unpacked', sheets(p), [])
    tell(p, roadFiles=offroad)
    until(p, 'the other road rolls', rolls, 30, watch)
    tell(p, scenery=1)
    p.expect('back to still pictures', (sheets(p), cars(p), p.told[-1]), ([], ['car/offroad-night.png'], ('wantsRoad', '')))
    tell(p, scenery=2)
    until(p, 'the road rolls again', rolls, 30, watch)
    p.place(*HIDDEN)
    p.wait(100)
    p.expect('held behind another app', big(held(p)), {})
    p.expect('the road behind another app', p.told[-1], ('wantsRoad', ''))
    p.place(*FULL)
    up(p, 'on the screen again', ['car/offroad-night.png'], watch)

    # the sky has a moon as soon as somebody says where it is
    p.find('sky').setProperty('moon', dict(height=40.0, direction=60.0, phase=150.0, tilt=0.0))
    until(p, 'the moon', lambda: 'sky/moon.png' in held(p), 5, watch)
    print(f'      most in memory: {most[0] / 1e6:.0f} MB, with {most[1]}')
    if most[0] > 135e6: p.bad.append(f'{most[0] / 1e6:.0f} MB in memory at once: {most[1]}')

    here = {f.relative_to(app.pkg / 'qml').as_posix() for f in (app.pkg / 'qml').rglob('*') if f.is_file() and f.suffix not in ('.qml', '.jpg', '.ttf')}
    p.expect('pictures that nobody asks for', sorted(here - set(asked)), [])
    shutil.rmtree(p.out / 'road')
    p.expect('sheets in the package', sorted(f.name for f in (app.pkg / 'qml').rglob('*.jpg')), sorted(f'{m}-{s}-{x}.jpg' for m in MODES for s in SCENES for x in SHEETS))


def page_torn(p):
    """What can go wrong unnoticed: a picture that cannot be read leaves dark words on the dark ground, or the page dark for ever."""
    from PySide6.QtGui import QColor
    said = len(p.said)
    ink = lambda: QColor(p.find('title').property('color')).name()
    tell(p, **NOTHING); tell(p, scenery=1, speed=0, hour='day'); p.place(*FULL)
    until(p, 'parked again after the part before', lambda: not p.find('car').property('driving'), 25)
    up(p, 'parked by day', ['img/p-day.png'])
    p.expect('words before a pale sky', ink(), '#0c2032')
    tell(p, hour='night')
    up(p, 'parked at night', ['img/p-night.png'])
    picture = app.pkg / 'qml/img/p-day.png'
    away = picture.rename(picture.with_suffix('.away'))
    try:
        tell(p, hour='day')
        until(p, 'it comes up without its picture', lambda: p.find('stage').property('has') == 'parked day' and p.find('stage').property('up') == 1)
        p.expect('words before the plain ground', ink(), '#ffffff')
        tell(p, hour='', speed=50, scenery=2)
        up(p, 'the road', ['car/comfort-dusk.png'])
        tell(p, roadFiles='/nowhere/comfort-dusk')
        until(p, 'it gives the sheets up', lambda: p.find('driving').property('torn'))
        p.expect('the still road stays', (cars(p), sheets(p), p.find('driving').property('rolls')), (['car/comfort-dusk.png'], [], False))
    finally: away.rename(picture)
    missing = {re.sub(r'.*Cannot open: file:///.*/', '', t) for t in p.said[said:]}
    p.expect('what Qt said', sorted(missing), ['comfort-dusk-a.bmp', 'comfort-dusk-as0.bmp', 'comfort-dusk-as1.bmp', 'comfort-dusk-b.bmp', 'comfort-dusk-bs0.bmp', 'comfort-dusk-bs1.bmp', 'p-day.png'])
    del p.said[said:]


def page_fits(p):
    """What the unit's own typeface may do: words out of the frame, over each other, too small. And buttons that are too small for a finger."""
    wide = dict(tyre1=2600, tyre2=2575, tyre3=2700, tyre4=2650, tyreRaw1=104, tyreRaw2=103, tyreRaw3=108, tyreRaw4=106, range=1040, fuelNow=248, fuelAverage=108, heading=225, outside=-18, coolant=104, gearbox=112, turbo=-40)
    states = {'nothing known': {}, 'needs a baseline': dict(speed=0, partsState=1), 'parked': dict(wide, speed=0, partsState=2),
              'low and open': dict(wide, speed=0, tyre2=2100, tyreRaw2=84, partsState=2, partsOpen=0b1111111111), 'one open': dict(wide, speed=0, partsState=2, partsOpen=0b0000000010),
              'drives with that': dict(wide, speed=188, tyre2=2100, tyreRaw2=84, partsState=2, partsOpen=0b1111111111),
              **{f'drives, {m}': dict(wide, speed=188, mode=m) for m in MODES}, 'race, turbo not known': dict(wide, speed=188, mode='dynamic', turbo=-1000), 'race, nothing known': dict(speed=188, mode='dynamic')}
    for scenery in 0, 1:
        tell(p, scenery=scenery, speed=0, partsState=2)
        comes(p, f'the typeface, scenery {scenery}', lambda: p.find('title').property('font').family().startswith('Saira'), scenery == 1)
        for what, values in states.items():
            tell(p, **NOTHING); tell(p, **values)
            stage = p.find('stage')
            for place in FULL, TILE:
                p.place(*place)
                until(p, f'it is up, {what}', lambda: stage.property('has') == stage.property('wanted') and stage.property('up') == scenery)
                p.wait(700)                                     # the numbers come in
                fits(p, f'{what}, {"tile" if place is TILE else "full"}, {"Saira" if scenery else "the own typeface"}')
                p.shot(f'fits-{scenery}-{what.replace(" ", "-").replace(",", "")}-{"tile" if place is TILE else "full"}')
            if values.get('speed') == 188:
                tell(p, speed=0)
                p.find('car').setProperty('driving', False)


def page():
    """qml/ in the PC's Qt 6. Each part says what it is for: what could go wrong there without anybody noticing"""
    p = app.page()
    if p.bad: return p.result()
    p.hear('marked', 'allShut', 'askGateway', 'wantsLook', 'wantsRoad')
    im = p.shot('tile-unknown')
    p.outside(im, (4, 600), (300, 315), (300, 900))
    p.expect('inside the tile', im.pixelColor(12, 890).name(), '#0b0f14')
    for part in page_words, page_drives, page_sheet, page_fits, page_pictures, page_torn: part(p)
    return p.result()


# the parts that take a minute and more begin first, so that the others run beside them
results = app.together({'gap': gap, 'hung': hung, 'skipped': skipped, 'private': private, 'decode': decode, 'absent': absent, 'odd': odd, 'other-unit': other_unit, 'killed': killed, 'mark': mark,
                        'position': position, 'disk': disk, 'shut': shut,
                        'engine': engine, 'engine-blocked': engine_blocked, 'engine-parked': engine_parked, 'engine-ended': engine_ended})
results.update(app.usual())
if not app.only or 'page' in app.only: results['page'] = page()     # last and here: Qt wants the first thread
app.report(results)
