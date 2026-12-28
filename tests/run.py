#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs the built program in the kit's simulator with a car (car_sim.py), and qml/ in the PC's Qt 6 with a stand-in for the program.

  run.py package-folder/ output-folder/ [part...]

kit/sim/ihu_app.py has the helpers and says what this cannot show."""
import ctypes
import os
import struct
import subprocess
import sys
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
            + unlike('nothing is given', of(), ([(0, 0)] * 4, (0, 0), [unknown] * 10)))


def page():
    p = app.page()
    if p.bad: return p.result()
    im = p.shot('tile')
    p.outside(im, (4, 600), (300, 315), (300, 900))
    p.expect('inside the tile', im.pixelColor(12, 890).name(), '#181818')
    p.tap('fullScreen')
    p.expect('told to the program', p.told, [('wantsFullScreen',)])
    p.place(10, 56, 748, 856, 1)
    p.shot('full')
    return p.result()


results = app.together({'decode': decode})
results.update(app.usual())
if not app.only or 'page' in app.only: results['page'] = page()     # last and here: Qt wants the first thread
app.report(results)
