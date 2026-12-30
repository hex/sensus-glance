#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The list of the packs and their pictures as C tables, for host/pictures.c.

  picture_table.py pictures/list.json build/picture_table.inc

What it writes is compiled into the program, which then reads the packs without looking again: so it checks each entry, and ends with the name of the one that is wrong."""
import json
import re
import sys
from pathlib import Path

SIDE_MOST = 4096
PACK_MOST = 64                                                  # host/pictures.h


def wrong(what): sys.exit(f'picture_table: {what}')


def whole(entry, *keys):
    """these are whole numbers, 0 or more"""
    return all(type(entry.get(k)) is int and entry[k] >= 0 for k in keys)


def packs_of(listed):
    names = set()
    if len(listed) > PACK_MOST: wrong(f'{len(listed)} packs, and the program has room for {PACK_MOST}')
    for i, p in enumerate(listed):
        name, sha = str(p.get('name')), str(p.get('sha256'))
        if not re.fullmatch('[0-9a-f]{16}', name): wrong(f'pack {i} has the name {name!r}, not 16 hex digits')
        if name in names: wrong(f'two packs have the name {name}')
        if not re.fullmatch('[0-9a-f]{64}', sha): wrong(f'pack {name} has the SHA-256 {sha!r}, not 64 hex digits')
        if not sha.startswith(name): wrong(f'pack {name} has not the first 16 digits of its SHA-256 as its name')
        if not whole(p, 'bytes') or not p['bytes']: wrong(f'pack {name} has {p.get("bytes")!r} bytes')
        if not re.fullmatch('[a-z-]{0,31}', str(p.get('road'))): wrong(f'pack {name} has the road {p.get("road")!r}, not up to 31 small letters and dashes')
        names.add(name)
    return listed


def pictures_of(listed, packs):
    names = set()
    if not listed: wrong('the list has no picture')
    for i, p in enumerate(listed):
        name = str(p.get('name'))
        if not re.fullmatch('[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*', name): wrong(f'picture {i} has the name {name!r}')
        if name in names: wrong(f'two pictures have the name {name}')
        if not whole(p, 'pack', 'offset', 'bytes', 'wide', 'high'): wrong(f'{name} has a number missing, or one that is not whole')
        if p['pack'] >= len(packs): wrong(f'{name} is in pack {p["pack"]}, and there are {len(packs)}')
        if not p['bytes'] or p['offset'] + p['bytes'] > packs[p['pack']]['bytes']: wrong(f'{name} is not inside its pack {packs[p["pack"]]["name"]}')
        if not all(0 < p[k] <= SIDE_MOST for k in ('wide', 'high')): wrong(f'{name} has {p["wide"]} x {p["high"]} points: 1 to {SIDE_MOST} a side')
        names.add(name)
    return listed


def main():
    if len(sys.argv) != 3: sys.exit(__doc__)
    source, to = map(Path, sys.argv[1:])
    try: whole_list = json.loads(source.read_text(encoding='utf-8'))
    except (OSError, ValueError) as e: wrong(f'{source}: {e}')
    if not isinstance(whole_list, dict) or whole_list.get('format') != 1: wrong(f'{source} has not the format 1')
    packs = packs_of(whole_list.get('packs', []))
    pictures = pictures_of(whole_list.get('pictures', []), packs)
    to.write_text(f'/* {source.as_posix()}, by tools/picture_table.py */\nstatic const PackEntry PACK[] = {{\n'
                  + ''.join(f'  {{ L"{p["name"]}", {p["bytes"]}, {{ {", ".join(f"0x{b:02x}" for b in bytes.fromhex(p["sha256"]))} }}, {{ L"{p["road"]}" }} }},\n' for p in packs) + '};\nstatic const PictureEntry PICTURE[] = {\n'
                  + ''.join(f'  {{ L"{p["name"]}", {p["pack"]}, {p["offset"]}, {p["bytes"]}, {{ {p["wide"]}, {p["high"]} }} }},\n' for p in pictures) + '};\n', encoding='ascii')


if __name__ == '__main__': main()
