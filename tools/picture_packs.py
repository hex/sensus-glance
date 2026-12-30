#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pictures for Glance. Run in the repository with Pillow and, for sheets, NumPy.

  picture_packs.py sheets pictures RENDERS           rebuild the sheets in build/sheets from the road renders
  picture_packs.py make pictures build/sheets        write build/pictures and pictures/list.json
  picture_packs.py compare pictures build/sheets     write the cuts and sizes for a board in build/compare

RENDERS has L4/ROAD/000.png to 029.png, far/ and L2/ROAD/s/air.png for rain and snow.
The renders are needed only once. Use --still 85 and --road 80 to set the two qualities for make.
"""
import argparse
import hashlib
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

PARTS = ('a', 'b', 'as0', 'as1', 'bs0', 'bs1')
SHEETS = Path('build/sheets')
PACKS = Path('build/pictures')
LIST = Path('pictures/list.json')


def read(path):
    try:
        with Image.open(path) as im:
            if max(im.size) > 4096: sys.exit(f'{path}: {im.size}, wanted at most 4096 on each side')
            return im.convert('RGBA' if im.has_transparency_data else 'RGB')
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        sys.exit(f'{path} cannot be read: {e}')


def small(frame, wide, high):
    """The centres of the pixels, as in light.py. Only the fast foreground loses two rows to one."""
    import numpy as np
    h, w = frame.shape[:2]
    if h == high * 2:
        frame = (frame + np.vstack((frame[:1], frame[:-1]))) / 2
    x = (np.arange(wide) + 0.5) * w / wide - 0.5
    y = (np.arange(high) + 0.5) * h / high - 0.5
    i, j = x.astype(int), y.astype(int)
    dx, dy = (x - i).astype('f')[:, None], (y - j).astype('f')[:, None, None]
    rows = frame[j] * (1 - dy) + frame[j + 1] * dy
    return rows[:, i] * (1 - dx) + rows[:, i + 1] * dx


def fast_frames(frames, mode):
    """Average nine moments of the moving loop. The nearer of the ground and the wall sets the motion."""
    import numpy as np
    scale = 682 / 748
    cx, cy = 370 * scale, (277 - 94.96) * scale
    wall = {'dynamic': 7.5, 'eco': 10}.get(mode)
    gap = 0.4 if mode == 'offroad' else 1
    # All thirty frames use the same coordinates. Take a strip at a time to keep the working set small.
    source = np.stack(frames, axis=2)
    result = np.zeros_like(source)
    for row in range(0, 768, 16):
        y, x = np.mgrid[row:row + 16, :682].astype('f')
        y -= cy
        x -= cx
        strip = result[row:row + 16]
        for moment in np.linspace(-0.34, 0.34, 9):
            before = int(np.floor(moment))
            t = moment - before
            for shift, distance, weight in ((before - 1, 1 + t, 1 - t), (before, t, t)):
                if not weight: continue
                d = distance * gap
                s = 1 + np.maximum(y, 0) * d / (1683 * scale)
                if wall: s = np.maximum(s, 1 + abs(x) * d / (935 * scale * wall))
                u, v = np.clip(cx + x / s, 0, 680.999), np.clip(cy + y / s, 0, 766.999)
                i, j = u.astype(int), v.astype(int)
                dx, dy = (u - i).astype('f')[..., None, None], (v - j).astype('f')[..., None, None]
                top = source[j, i] * (1 - dx) + source[j, i + 1] * dx
                bottom = source[j + 1, i] * (1 - dx) + source[j + 1, i + 1] * dx
                strip += np.roll(top * (1 - dy) + bottom * dy, -shift, axis=2) * np.float32(weight / 9)
    return np.moveaxis(result, 2, 0)


def render(root, road):
    import numpy as np
    mode, scene = road.split('-', 1)
    if scene.startswith(('rain', 'snow')):
        sky = root / 'L2' / road / 's/air.png'
    else:
        sky = root / 'far' / (('dyn-' if mode == 'dynamic' else 'plain-') + scene + '.png')
    files = [root / 'L4' / road / f'{i:03}.png' for i in range(30)]
    missing = [str(p) for p in [sky, *files] if not p.is_file()]
    if missing:
        print(f'{", ".join(missing)} missing, using JPEG for {road}', file=sys.stderr)
        return {}
    far = np.asarray(read(sky).convert('RGB'), dtype='f')
    frames = []
    for path in files:
        rgba = np.asarray(read(path).convert('RGBA'), dtype='f')
        if rgba.shape[0] == 767: rgba = np.vstack((rgba, rgba[-1:]))
        alpha = rgba[:, :, 3:] / 255
        frames.append(rgba[:, :, :3] * alpha + far * (1 - alpha))

    def tiles(parts, across, rows):
        h, w = parts[0].shape[:2]
        sheet = Image.new('RGB', (across * w, rows * h))
        for i, part in enumerate(parts):
            sheet.paste(Image.fromarray(np.rint(part).astype('uint8')), (i % across * w, i // across * h))
        return sheet

    # The halves stay within the unit's limit of 2048. The last two places on bs1 stay black.
    top = [f[:256] for f in frames]
    bottom = [small(f[252:], 512, 387) for f in frames]
    fast = fast_frames(frames, mode)
    return {'as0': tiles(top[:15], 3, 5), 'as1': tiles(top[15:], 3, 5),
            'bs0': tiles(bottom[:16], 4, 4), 'bs1': tiles(bottom[16:], 4, 4),
            'a': tiles([small(f[:256], 512, 192) for f in fast], 4, 8),
            'b': tiles([small(f[252:], 341, 258) for f in fast], 6, 5)}


def sheets(stills, root):
    if not (root / 'L4').is_dir(): sys.exit(f'{root}/L4 is missing')
    SHEETS.mkdir(parents=True, exist_ok=True)
    roads = sorted({p.stem.rsplit('-', 1)[0] for p in (stills / 'run').glob('*.jpg')})
    if not roads: sys.exit(f'no roads in {stills}/run')

    def rebuild(road):
        made = render(root, road)
        originals = {}
        scores = []
        checks = []
        for part in PARTS:
            name = f'{road}-{part}'
            path = stills / 'run' / f'{name}.jpg'
            original = originals[part] = read(path)
            if not made: continue
            sheet = made[part]
            if sheet.size != original.size: sys.exit(f'{path}: rebuilt at {sheet.size}, wanted {original.size}')
            difference = ImageStat.Stat(ImageChops.difference(original, sheet))
            scores.append((sum(difference.mean) / 3, name, max(b for a, b in difference.extrema)))
            # Some renders predate the snow on the stones. Compare like with like so JPEG noise
            # alone cannot rule out a good render. Rounding in the two encoders costs under one level.
            copy = io.BytesIO()
            sheet.save(copy, 'JPEG', quality=88)
            with Image.open(copy) as jpeg:
                checks.append((sum(ImageStat.Stat(ImageChops.difference(original, jpeg)).mean) / 3, name))
        if checks and max(checks)[0] > 1:
            mean, name = max(checks)
            print(f'{name} differs by {mean:.4f}/255 even at JPEG 88, using JPEG for {road}', file=sys.stderr)
            made = {}
            scores = []
        for part, sheet in (made or originals).items():
            sheet.save(SHEETS / f'{road}-{part}.png', compress_level=1)
        return scores

    with ThreadPoolExecutor(4) as pool:
        scores = [score for group in pool.map(rebuild, roads) for score in group]
    print(f'{len(roads) * 6} sheets, {len(scores)} from renders, {len(roads) * 6 - len(scores)} from JPEG')
    if not scores: return
    mean, name, _ = max(scores)
    peak, where = max((peak, name) for _, name, peak in scores)
    print(f'Worst mean absolute RGB difference from JPEG {mean:.4f}/255 on {name}, peak {peak}/255 on {where}')


def sources(stills, folder):
    """The order here is also the order in the packs."""
    pictures = {}
    roads = {}

    def add(name, path):
        if name in pictures: sys.exit(f'{path}: {name} also in {pictures[name]}')
        pictures[name] = path

    for directory in ('img', 'car', 'far', 'run', 'sky', 'wheel'):
        for path in (stills / directory).rglob('*.png'):
            name = path.relative_to(stills).with_suffix('').as_posix()
            if name.startswith('img/i-') or name in ('img/mark', 'img/mark-l', 'img/more', 'img/close'): continue
            add(name, path)
    result = [(name, path, '') for name, path in sorted(pictures.items())]
    if not result: sys.exit(f'no still pictures in {stills}')

    # Include the roads beside the still pictures so a whole missing road cannot go unnoticed.
    for path in (stills / 'run').glob('*.jpg'):
        roads[path.stem.rsplit('-', 1)[0]] = '.png'
    if not folder.is_dir(): sys.exit(f'{folder} is missing')
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in ('.png', '.jpg', '.jpeg'): continue
        road, _, part = path.stem.rpartition('-')
        if not road or part not in PARTS: continue
        roads[road] = path.suffix
        add(f'run/{path.stem}', path)
    if not roads: sys.exit(f'no road sheets in {folder}')
    for road, suffix in sorted(roads.items()):
        for part in PARTS:
            name = f'run/{road}-{part}'
            if name not in pictures or pictures[name].parent != folder:
                sys.exit(f'{folder}/{road}-{part}{suffix} is missing')
            result.append((name, pictures[name], road))
    return result


def webp(im, quality):
    out = io.BytesIO()
    im.save(out, 'WEBP', quality=quality, method=6, alpha_quality=95)
    return out.getvalue()


def lines(entries):
    return ',\n'.join('  ' + json.dumps(entry, ensure_ascii=False) for entry in entries)


def make(files, still, road):
    def encode(item):
        name, path, route = item
        im = read(path)
        clear = im.mode == 'RGBA' and im.getchannel('A').getextrema()[0] < 255
        return name, route, im.size, clear, webp(im, road if route else still)

    packs, pictures = [], []
    raw = bytearray()
    current = ''
    PACKS.mkdir(parents=True, exist_ok=True)

    def finish():
        # The downloader refuses anything larger, including a single road at high quality.
        if len(raw) > 4_000_000:
            owner = current or pictures[-1]['name']
            sys.exit(f'{owner}: pack of {len(raw)} bytes, wanted at most 4000000')
        sha = hashlib.sha256(raw).hexdigest()
        packs.append(dict(name=sha[:16], bytes=len(raw), sha256=sha, road=current))
        (PACKS / f'{sha[:16]}.pack').write_bytes(raw)
        raw.clear()

    with ThreadPoolExecutor(8) as pool:
        for name, route, (wide, high), clear, data in pool.map(encode, files):
            if raw and (route != current or (not route and len(raw) + len(data) > 2_000_000)): finish()
            current = route
            pictures.append(dict(name=name, pack=len(packs), offset=len(raw), bytes=len(data), wide=wide, high=high, clear=clear))
            raw.extend(data)
    finish()

    # Publish the list only after all the pictures could be read and packed.
    LIST.parent.mkdir(parents=True, exist_ok=True)
    listing = '{"format": 1,\n "packs": [\n' + lines(packs) + '],\n "pictures": [\n' + lines(pictures) + ']}\n'
    temporary = LIST.with_suffix('.tmp')
    temporary.write_text(listing, encoding='utf-8')
    temporary.replace(LIST)
    keep = {p['name'] + '.pack' for p in packs}
    for path in PACKS.iterdir():
        if path.is_file() and path.name not in keep: path.unlink()
    sizes = [p['bytes'] for p in packs]
    print(f'{sum(not route for _, _, route in files)} still pictures, {sum(bool(p["road"]) for p in packs)} roads, '
          f'{len(packs)} packs, largest {max(sizes):,} bytes, all together {sum(sizes):,} bytes')


def compare(stills, files):
    folder = Path('build/compare')
    folder.mkdir(parents=True, exist_ok=True)
    cuts = [
        ('Day sky, pale bands', 'img/p-day', (235, 200, 935, 550)),
        ('Dusk sky, bands above the mountains', 'img/p-dusk', (100, 265, 800, 615)),
        ('Stars against dark blue', 'sky/stars-comfort', (24, 0, 724, 240)),
        ('Day car, roof and tyre edges', 'car/comfort-day', (10, 0, 710, 700)),
        ('Night car, roof and tyre edges', 'car/comfort-night', (10, 0, 710, 700)),
        ('Wheel, tread in shadow', 'wheel/day', (0, 0, 648, 312)),
        ('Lake, reflections by the bonnet', 'img/p-day', (0, 510, 700, 890)),
        ('Day road, cliffs by the horizon', 'run/dynamic-day-as0', (0, 0, 682, 256)),
        ('Dusk road, trees against the sky', 'run/eco-dusk-as0', (0, 0, 682, 256)),
        ('Snow road, tracks and mist', 'run/comfort-snowday-as0', (0, 0, 682, 256)),
    ]
    qualities = (85, 80, 75)
    totals = {False: [0] * 4, True: [0] * 4}
    kinds = {}

    def measure(item):
        name, path, road = item
        original = stills / f'{name}.jpg' if road else path
        im = read(path)
        # Compress the whole picture. Cropping before encoding changes the edges and the bit budget.
        versions = [webp(im, q) for q in qualities]
        for row, (_, source, box) in enumerate(cuts, 1):
            if source != name: continue
            for column, data in enumerate([None, *versions], 1):
                with Image.open(original if data is None else io.BytesIO(data)) as picture:
                    cut = picture.crop(box).convert('RGBA')
                    ground = Image.new('RGB', cut.size, '#15212f')
                    ground.paste(cut, mask=cut.getchannel('A'))
                    ground.save(folder / f'{row}-{column}.png')
        return name, bool(road), [original.stat().st_size, *map(len, versions)]

    with ThreadPoolExecutor(8) as pool:
        for name, road, sizes in pool.map(measure, files):
            kinds[name] = road
            for i, size in enumerate(sizes): totals[road][i] += size
    cells = []
    for row, (label, name, _) in enumerate(cuts, 1):
        if name not in kinds: sys.exit(f'{name} is missing for the comparison')
        for column, size in enumerate(totals[kinds[name]], 1):
            cells.append(dict(row=row, column=column, label=label, mb=round(size / 1e6, 3)))
    (folder / 'index.json').write_text('[\n' + lines(cells) + ']\n', encoding='utf-8')
    for column, label in enumerate(('Original', *qualities)):
        still, road = totals[False][column], totals[True][column]
        print(f'{label}: stills {still:,} bytes, roads {road:,} bytes, together {still + road:,} bytes')


def quality(text):
    value = int(text)
    if not 0 <= value <= 100: raise argparse.ArgumentTypeError(f'{text}, wanted 0 to 100')
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('sheets', 'make', 'compare'))
    parser.add_argument('stills', type=Path)
    parser.add_argument('folder', type=Path, metavar='SHEETS')
    parser.add_argument('--still', type=quality, default=85)
    parser.add_argument('--road', type=quality, default=80)
    args = parser.parse_args()
    if args.command == 'sheets': sheets(args.stills, args.folder)
    elif args.command == 'compare': compare(args.stills, sources(args.stills, args.folder))
    else: make(sources(args.stills, args.folder), args.still, args.road)


if __name__ == '__main__': main()
