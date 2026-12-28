#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Runs the built program in the kit's simulator, and qml/ in the PC's Qt 6 with a stand-in for the program.

  run.py package-folder/ output-folder/ [part...]

kit/sim/ihu_app.py has the helpers and says what this cannot show."""
import os
import struct
import sys
from pathlib import Path

KIT = Path(os.environ.get('KIT') or Path(__file__).resolve().parents[1] / 'kit')
sys.path.insert(0, str(KIT / 'sim'))
import ihu_app  # noqa: E402
import ihu_logs  # noqa: E402
import ihu_loop  # noqa: E402
import ihu_trouble  # noqa: E402

for part in (ihu_app, ihu_logs, ihu_loop, ihu_trouble): part.SIM = Path(__file__).resolve().parent / 'car_sim.py'      # the kit's checks run with a car too
app = ihu_app.App(sys.argv[1], sys.argv[2], sys.argv[3:])


def kept():
    """the number is on the disk at once, and comes back after the app was ended without a word"""
    log, bad, _ = app.unit('kept', '--state 0.3,3 --signal 1,counted,7 --exit-after 2')
    f = app.data('kept') / 'count'
    if not f.exists() or struct.unpack('<i', f.read_bytes()[:4])[0] != 7: bad.append('7 is not on the disk')
    log, again, _ = app.unit('kept', '--state 0.3,3 --exit-after 2')
    return bad + again + ['7 is not given back'] * ('main.qml gets back 7' not in log)


def page():
    p = app.page()
    if p.bad: return p.result()
    p.hear('counted')
    p.expect('at first', p.find('number').property('text'), '0')
    im = p.shot('tile')
    p.outside(im, (4, 600), (300, 315), (300, 900))
    p.expect('inside the tile', im.pixelColor(12, 890).name(), '#181818')
    p.tap('more'); p.tap('more')
    p.expect('after two taps', p.find('number').property('text'), '2')
    p.tap('fullScreen')
    p.expect('told to the program', p.told, [('counted', 1), ('counted', 2), ('wantsFullScreen',)])
    p.place(10, 56, 748, 856, 1)
    p.set('back', 41)
    p.tap('more')
    p.expect('given back, and one more', (p.get('count'), p.told[-1]), (42, ('counted', 42)))
    p.shot('full')
    return p.result()


results = app.together({'kept': kept})
results.update(app.usual())
if not app.only or 'page' in app.only: results['page'] = page()     # last and here: Qt wants the first thread
app.report(results)
