#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The WebP files as a car will read them, without the car or a connection."""
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


class Pictures(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=ROOT / 'build')
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name)
        self.listing = self.home / 'pictures/list.json'
        self.folder = self.home / 'build/pictures'
        for folder in ('stills/img/above', 'sheets'):
            (self.home / folder).mkdir(parents=True)
        glass = Image.new('RGBA', (9, 6), 'white')
        glass.putpixel((1, 2), (0, 0, 0, 0))
        self.alpha = glass.getchannel('A').tobytes()
        glass.save(self.home / 'stills/img/above/glass.png')
        for name in ('p-day', 'i-gearbox', 'mark', 'mark-l', 'more', 'close'):
            Image.new('RGB', (7, 5), 'red').save(self.home / f'stills/img/{name}.png')
        self.parts = ('a', 'b', 'as0', 'as1', 'bs0', 'bs1')
        for i, part in enumerate(self.parts):
            Image.new('RGB', (10 + i, 8), 'blue').save(self.home / f'sheets/comfort-day-{part}.png')

    def make(self):
        return subprocess.run([sys.executable, ROOT / 'tools/picture_packs.py', 'make', 'stills', 'sheets'],
                              cwd=self.home, text=True, capture_output=True)

    def test_pictures(self):
        run = self.make()
        self.assertEqual(run.returncode, 0, run.stderr)
        listing = self.listing.read_bytes()
        data = json.loads(listing)
        self.assertEqual(data['format'], 1)
        self.assertEqual([p['road'] for p in data['packs']], ['', 'comfort-day'])
        files = {f.name: f.read_bytes() for f in self.folder.iterdir()}
        for pack in data['packs']:
            raw = files[pack['name'] + '.pack']
            sha = hashlib.sha256(raw).hexdigest()
            self.assertEqual((pack['name'], pack['bytes'], pack['sha256']), (sha[:16], len(raw), sha))
        sizes = {'img/above/glass': (9, 6), 'img/p-day': (7, 5)}
        sizes.update({f'run/comfort-day-{part}': (10 + i, 8) for i, part in enumerate(self.parts)})
        self.assertCountEqual([p['name'] for p in data['pictures']], sizes.keys())
        ends = [0, 0]
        for p in data['pictures']:
            name, number, start = p['name'], p['pack'], p['offset']
            self.assertEqual(number, int(name.startswith('run/')))
            self.assertEqual(start, ends[number])
            ends[number] += p['bytes']
            raw = files[data['packs'][number]['name'] + '.pack'][start:ends[number]]
            with Image.open(io.BytesIO(raw)) as im:
                self.assertEqual(im.format, 'WEBP')
                self.assertEqual(im.size, sizes[name])
                self.assertEqual(im.size, (p['wide'], p['high']))
                clear = name == 'img/above/glass'
                self.assertIs(p['clear'], clear)
                alpha = self.alpha if clear else b'\xff' * (im.width * im.height)
                self.assertEqual(im.convert('RGBA').getchannel('A').tobytes(), alpha)
        self.assertEqual(ends, [p['bytes'] for p in data['packs']])
        (self.folder / 'old.pack').touch()
        run = self.make()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.listing.read_bytes(), listing)
        self.assertEqual({f.name: f.read_bytes() for f in self.folder.iterdir()}, files)

    def test_five_sheets(self):
        (self.home / 'sheets/comfort-day-bs1.png').unlink()
        run = self.make()
        self.assertEqual(run.stderr, 'sheets/comfort-day-bs1.png is missing\n')
        self.assertEqual(run.returncode, 1)
        self.assertFalse(self.listing.exists())


if __name__ == '__main__':
    (ROOT / 'build').mkdir(exist_ok=True)
    unittest.main()
