#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The WebP files as a car will read them, without the car or a connection."""
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'tools'))
import publish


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


class Release(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=ROOT / 'build')
        self.addCleanup(scratch.cleanup)
        home = Path(scratch.name)
        self.enterContext(patch.object(publish, 'HERE', home))
        self.enterContext(patch('urllib.request.urlopen', self.urlopen))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

        # A real manifest and an earlier public version let index reach the picture check.
        (home / 'app.conf').write_bytes((ROOT / 'app.conf').read_bytes())
        app = publish.release()
        self.index = home / 'spappstore.json'
        self.before = json.dumps({'apps': [dict(id=app['id'], version='2000.1.1', versionCode=0)]}).encode()
        self.index.write_bytes(self.before)
        self.package = home / app['url'].rsplit('/', 1)[1]
        self.served, self.asked, packs = {publish.PUBLIC_INDEX: self.before}, [], []
        for road, data in [('', b'stills'), ('comfort-day', b'road')]:
            sha = hashlib.sha256(data).hexdigest()
            packs.append(dict(name=sha[:16], sha256=sha, bytes=len(data), road=road))
            url = f'https://raw.githubusercontent.com/hex/sensus-glance-pictures/main/{sha[:16]}.pack'
            self.served[url] = data
            if road: self.road = url
        (home / 'pictures').mkdir()
        (home / 'pictures/list.json').write_text(json.dumps(dict(format=1, packs=packs)), encoding='utf-8')
        with zipfile.ZipFile(self.package, 'w') as package:
            sums = self.built_with([bytes.fromhex(p['sha256']) for p in packs])
            names = [(sha.hex()[:16] + '\0').encode('utf-16le') for sha in sums]
            package.writestr('glance.exe', b'MZ code' + b' and '.join(sums + names))
            package.writestr('store.json', json.dumps({k: app[k] for k in ('version', 'summary', 'author', 'ihu')}))
            manifest = (f'[Common]\nPackageID={app["id"]}\nApplicationName={app["name"]}\n'
                        f'ApplicationVersion={app["versionCode"]}\nBuildVersion=v{app["version"]}\n')
            package.writestr('ManifestFile.ini', manifest.encode('utf-16'))
        self.served[app['url']] = self.package.read_bytes()

    def built_with(self, sums):
        """The SHA-256 that the program in the package has of each pack in the list."""
        return sums

    def urlopen(self, request, timeout):
        address = request.full_url
        self.asked.append(address)
        if address not in self.served: raise urllib.error.HTTPError(address, 404, 'missing', {}, None)
        return io.BytesIO(self.served[address])

    def test_public_packs(self):
        publish.index(self.package)
        self.assertCountEqual(self.asked, self.served.keys())
        self.assertEqual(json.loads(self.index.read_bytes())['apps'][0]['version'], publish.release()['version'])

    def test_missing_pack(self):
        del self.served[self.road]
        with self.assertRaises(SystemExit) as error: publish.index(self.package)
        self.assertIn(self.road.split('/')[-1], str(error.exception))
        self.assertEqual(self.index.read_bytes(), self.before)

    def test_changed_byte(self):
        self.served[self.road] = b'toad'
        with self.assertRaises(SystemExit) as error: publish.index(self.package)
        self.assertIn(self.road.split('/')[-1], str(error.exception))
        self.assertIn('sha256', str(error.exception))
        self.assertEqual(self.index.read_bytes(), self.before)


class ReleaseOfAnotherList(Release):
    """The road's pack was made again after the package was built, so the cars would ask for a pack that nobody has checked."""
    test_public_packs = test_missing_pack = test_changed_byte = None

    def built_with(self, sums): return [sums[0], hashlib.sha256(b'the road before').digest()]

    def test_another_list(self):
        with self.assertRaises(SystemExit) as error: publish.index(self.package)
        self.assertEqual(str(error.exception), f'{self.package}: glance.exe has not the SHA-256 of {self.road.split("/")[-1]}, which pictures/list.json has: it was built with another list')
        self.assertNotIn(self.road, self.asked)
        self.assertEqual(self.index.read_bytes(), self.before)


class ReleaseWithExtraPack(Release):
    test_public_packs = test_missing_pack = test_changed_byte = None
    extra = hashlib.sha256(b'another road').digest()

    def built_with(self, sums): return [*sums, self.extra]

    def test_extra_pack(self):
        with self.assertRaises(SystemExit) as error: publish.index(self.package)
        self.assertEqual(str(error.exception), f'{self.package}: glance.exe has {self.extra.hex()[:16]}.pack, which pictures/list.json does not have: it was built with another list')
        self.assertFalse(any(url.endswith('.pack') for url in self.asked))
        self.assertEqual(self.index.read_bytes(), self.before)


if __name__ == '__main__':
    (ROOT / 'build').mkdir(exist_ok=True)
    unittest.main()
