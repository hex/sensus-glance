#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Copies the pictures and typefaces that the page names out of the mock of the look, and nothing else of it.

  pictures.py MOCK SHEETS        MOCK: the mock's folder; SHEETS: the folder with the sharp road sheets in halves of at most 2048 points

The typefaces and the icons go to qml/, which is in the package. All other pictures go to pictures/, out of which tools/picture_packs.py makes the packs; the package has none of those.
The unit's Qt reads neither JPEG nor, as far as anybody has seen, SVG. So all of them become PNG here, but for the sheets of the moving
road, pictures/run/ROAD-SHEET.jpg: as PNG those would be five times as large.
The part "page" of tests/run.py fails when the page asks for a picture that is not here, and when there is one that it never asks for.
Needs PySide6-Essentials."""
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter
from PySide6.QtSvg import QSvgRenderer

MODES = ('comfort', 'eco', 'dynamic', 'offroad')
DAY, DARK = ('day', 'rainday', 'snowday'), ('dusk', 'night', 'rainnight', 'snownight')
SCENES = DAY + DARK
TREADS = ('day', 'dusk', 'night', 'red', 'snow', 'mud-day', 'mud-dusk', 'mud-night', 'xray', 'hot')
ICONS = ('average', 'coolant', 'frost', 'fuel', 'gearbox', 'outside', 'range', 'tyre')
KNOBS = ('mark', 'more', 'close')
KNOB_POINTS = 84                                                # twice what the page shows

PACKAGE = [                                                     # without an ending, as the next: whichever the mock has
    *(f'img/i-{n}' for n in ICONS), 'img/i-range-l', 'img/i-tyre-w', 'img/i-tyre-a',
    *(f'img/{n}' for n in KNOBS), 'img/mark-l',
    *(f'type/saira-{w}' for w in ('400', '500', 'i600')),
]
PICTURES = [
    *(f'car/{m}-{s}' for m in MODES for s in SCENES), 'car/glass',
    *(f'far/{r}-{s}' for r in ('plain', 'dyn') for s in SCENES),
    *(f'run/{m}-{s}-light' for m in MODES for s in SCENES), *(f'run/{m}-{s}-dark' for m in MODES for s in DARK),
    *(f'run/{m}-{s}-m0' for m in MODES for s in ('day', 'dusk')), 'run/eco-day-m', 'run/dynamic-day-m',
    *(f'wheel/{t}{speed}' for t in TREADS for speed in ('', '-fast')),
    *(f'img/p-{s}' for s in SCENES), *(f'img/low-{i}' for i in range(4)),
    *(f'img/{n}' for n in ('tail', 'tail-on', 'lamps', 'lamps-rest', 'lamps-on', 'pool', 'blink', 'glow', 'lamp', 'contact', 'drop', 'vapour-back', 'vignette', 'vignette-day', 'wake-wet', 'wake-snow', 'wake-dust', 'edges-day', 'edges-dark')),
    *(f'img/ahead-{m}' for m in MODES),
    *(f'img/water-{s}-{side}' for s in SCENES for side in 'lr'), 'img/mist-lake', 'img/clouds', 'img/clouds-dusk', 'img/cover',
    'img/parked-title', *(f'img/above/{n}' for n in ('floor', 'snow', 'wet', 'shade', 'sill', 'shut', 'bare', 'lid', 'beam', 'red', 'puddle', 'cabin', 'jamb', 'beads', 'wipers', 'ripple')), *(f'img/above/air-{i}' for i in range(5, 10)),
    *(f'img/above/{n}-{i}' for n in ('leaf', 'leafshade', 'leafline') for i in range(4)),
    *(f'sky/{n}' for n in ('bird', 'moon', 'moonlight', 'stars-comfort', 'stars-dynamic', 'stars-eco')),
]


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix in ('.png', '.ttf'): shutil.copyfile(source, target); return
    if source.suffix == '.svg':
        im = QImage(KNOB_POINTS, KNOB_POINTS, QImage.Format_ARGB32)
        im.fill(Qt.transparent)
        painter = QPainter(im)
        painter.setRenderHint(QPainter.Antialiasing)
        QSvgRenderer(str(source)).render(painter, QRectF(im.rect()))
        painter.end()
    else:
        im = QImageReader(str(source)).read()
        if im.isNull(): sys.exit(f'{source} cannot be read')
    if not im.save(str(target), 'PNG'): sys.exit(f'{target} cannot be written')


def still(sheets, road, target):
    """the first picture of a road's loop, out of its two sharp sheets, as Glide.qml lays them: one point at each edge stays out"""
    im = QImage(748, 838, QImage.Format_RGB888)
    painter = QPainter(im)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    for part, wide, high, y, tall in ('as0', 682, 256, 0, 277.58), ('bs0', 512, 387, 276.85, 561):
        painter.drawImage(QRectF(0, y, 748, tall), QImageReader(str(sheets / f'run/{road}-{part}.jpg')).read(), QRectF(1, 1, wide - 2, high - 2))
    painter.end()
    if not im.save(str(target), 'PNG'): sys.exit(f'{target} cannot be written')


def main():
    if len(sys.argv) != 3: sys.exit(__doc__)
    mock, sheets = map(Path, sys.argv[1:])
    here = Path(__file__).resolve().parent.parent
    qml, pictures = here / 'qml', here / 'pictures'
    folders = [*(qml / n for n in ('img', 'type')), *(pictures / n for n in ('car', 'far', 'run', 'wheel', 'img', 'sky'))]
    for folder in folders: shutil.rmtree(folder, ignore_errors=True)
    for to, names in (qml, PACKAGE), (pictures, PICTURES):
        for name in names:
            found = [f for f in (mock / f'{name}{end}' for end in ('.png', '.jpg', '.svg', '.ttf')) if f.exists()]
            if len(found) != 1: sys.exit(f'{name}: {len(found)} of them in {mock}')
            copy(found[0], to / f'{name}{".ttf" if found[0].suffix == ".ttf" else ".png"}')
    for road in (f'{m}-{s}' for m in MODES for s in SCENES):
        still(sheets, road, pictures / f'run/{road}-still.png')
        for part in ('a', 'b'): shutil.copyfile(mock / f'run/{road}-{part}.jpg', pictures / f'run/{road}-{part}.jpg')
        for part in ('as0', 'as1', 'bs0', 'bs1'): shutil.copyfile(sheets / f'run/{road}-{part}.jpg', pictures / f'run/{road}-{part}.jpg')
    files = [f for folder in folders for f in folder.rglob('*') if f.is_file()]
    print(len(files), 'files,', round(sum(f.stat().st_size for f in files) / 1e6), 'MB')


main()
