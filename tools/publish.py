#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The steps of a release after kit/skills/sensus-kit/scripts/release.py has built the package, and the check of the links before it.

  publish.py links         before the tag: the links in the documents lead somewhere
  publish.py notes         before the tag: prints the text of the release, and the commands from the tag on
  publish.py index ZIP     once this ZIP and its picture packs are public: writes version, address, size and SHA-256 into spappstore.json
  publish.py public        once spappstore.json is pushed: the public index, and the package at its address, are the ones from here

It never pushes, tags, commits or makes a release. It prints the next command, for the maintainer to approve: a push of spappstore.json to main reaches cars.
It asks for everything without a login, as a car does. A refusal says what was found where and what was wanted, and ends with exit code 1.
"links" sees [text](target), [name]: target, one address in quotes after src, srcset or href, and an address by itself, not other ways to write a link. It does not look for the #anchor
in an address on the web, and an address that refuses robots counts as not checked. Needs Python 3.13 and git."""
import collections
import configparser
import functools
import hashlib
import html
import http.client
import json
import posixpath
import re
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

HERE = Path(__file__).resolve().parent.parent
REPOSITORY = 'https://github.com/hex/sensus-glance'
PUBLIC_INDEX = 'https://raw.githubusercontent.com/hex/sensus-glance/main/spappstore.json'
PICTURES = 'https://raw.githubusercontent.com/hex/sensus-glance-pictures/main'
DOCUMENTS = ('README.md', 'CHANGELOG.md', 'THIRD-PARTY.md', 'AGENTS.md')
SILENCE = 20                                                    # seconds that a server may say nothing
LAG, PAUSE = 360, 30                                            # seconds: GitHub keeps a raw file for five minutes
VERSION = r'[0-9]{4}\.(?:[1-9]|1[0-2])\.[1-9][0-9]*'
FORMS = {'PackageID': r'0x[0-9A-Fa-f]{8}', 'ApplicationName': r'.+', 'ViewProcess': r'.+\.exe', 'Version': r'[1-9][0-9]*', 'VersionName': VERSION, 'Author': r'.+', 'Summary': r'.+', 'IHU': r'.+'}

# where a link leads: [text](target) and pictures, src and href in HTML, [name]: target, and an address by itself. A pair of brackets may be part of it
LINK = re.compile(r'''\]\(\s*<?((?:[^()\s<>]|\([^()\s]*\))+)
                    | \b(?:src|srcset|href)=["']([^"'\s]+)
                    | ^[ ]{0,3}\[[^\]^][^\]]*\]:\s*<?([^\s>]+)
                    | (https?://(?:[^()\[\]|\s<>"]|\([^()\s]*\))*[^()\[\]|\s<>".,:;!?*_'])''', re.X | re.M)


def read(name):
    try: return (HERE / name).read_text(encoding='utf-8')
    except OSError as e: sys.exit(f'{name}: {e.strerror}, wanted a file')


def git(*words): return subprocess.run(['git', '-C', str(HERE), *words], stdout=subprocess.PIPE, text=True, check=True).stdout


def differences(where, found, wanted):
    return [f'{where}: {k} is {repr(found[k]) if k in found else "not there"}, wanted {v!r}' for k, v in wanted.items() if k not in found or found[k] != v]


def agree(where, found, wanted):
    if bad := differences(where, found, wanted): sys.exit('\n'.join(bad))


def release():
    """the version in app.conf, in the words of spappstore.json. A comment begins at a semicolon, as for kit/tools/ihu-manifest.py"""
    conf = {}
    for line in read('app.conf').splitlines():
        key, eq, value = line.split(';', 1)[0].partition('=')
        if eq: conf[key.strip()] = value.strip()
    for key, form in FORMS.items():
        if not re.fullmatch(form, conf.get(key, '')): sys.exit(f'app.conf: {key} is {conf.get(key, "")!r}, wanted the form {form}')
    version = conf['VersionName']
    package = f'{conf["ViewProcess"].removesuffix(".exe")}-{version}.zip'
    return {'id': f'0x{int(conf["PackageID"], 0):08X}', 'name': conf['ApplicationName'], 'version': version, 'versionCode': int(conf['Version']), 'summary': conf['Summary'],
            'author': conf['Author'], 'url': f'{REPOSITORY}/releases/download/v{version}/{package}', 'ihu': conf['IHU'].split()}


def app_in(where, text, wanted):
    """an index, and the one app in it that has the ID of app.conf"""
    try: index = json.loads(text)
    except ValueError as e: sys.exit(f'{where}: {e}, wanted JSON')
    found = [a for a in index.get('apps', []) if a.get('id') == wanted['id']]
    if len(found) != 1: sys.exit(f'{where}: {len(found)} apps have the ID {wanted["id"]}, wanted 1')
    return index, found[0]


def ask(address): return urllib.request.urlopen(urllib.request.Request(quote(address, safe="%/:?#[]@!$&'()*+,;=~"), headers={'User-Agent': 'link-check'}), timeout=SILENCE)


def public(address, take):
    """what take() makes of the answer that everybody gets"""
    try:
        with ask(address) as answer: return take(answer)
    except (OSError, http.client.HTTPException) as e: sys.exit(f'{address}: {e}, wanted a public file')


def weigh(stream):
    """size and SHA-256 of a stream, of which nothing is kept"""
    size, sha = 0, hashlib.sha256()
    while block := stream.read(1 << 20):
        size += len(block)
        sha.update(block)
    return {'size': size, 'sha256': sha.hexdigest()}


def number(version): return [int(n) for n in version.split('.')]


def then(*commands): return 'Next, each only when the maintainer says so:\n' + '\n'.join(f'  {c if isinstance(c, str) else shlex.join(c)}' for c in commands)


def prose(name):
    """a document without its fenced code"""
    return re.sub(r'^ *(\x60{3,}|~{3,}).*?^ *\1[\x60~]* *$', '', read(name), flags=re.M | re.S)


@functools.cache
def anchors(name):
    """the anchors that GitHub makes in a document: one for each heading, with a number from the second of the same name on, and those set by hand"""
    text, seen = prose(name), collections.Counter()
    found = set(re.findall(r'<[^>]+\b(?:id|name)="([^"]+)"', text))
    for marked, underlined in re.findall(r'^ {0,3}#{1,6} +(.+)|^ {0,3}(\S.*)\n {0,3}(?:=+|-+) *$', text, re.M):
        heading = html.unescape(re.sub(r'\[([^\]]*)\]\([^)]*\)|<[^>]+>', r'\1', marked or underlined))
        anchor = re.sub(r'[^\w\- ]', '', heading.strip(' #').lower()).replace(' ', '-')
        found.add(f'{anchor}-{seen[anchor]}' if seen[anchor] else anchor)
        seen[anchor] += 1
    return found


@functools.cache
def on_the_web(address):
    try:
        with ask(address): return 'alive', ''
    except urllib.error.HTTPError as e: return 'not checked' if e.code in (403, 429) else 'dead', f'the answer is {e.code}, wanted 200'
    except (OSError, http.client.HTTPException, ValueError) as e: return 'dead', f'no answer: {e}, wanted 200'


def in_git(document, target, files):
    link = urlsplit(target)
    if link.scheme or link.netloc: return 'not checked', 'neither a file nor an address on the web'
    path, anchor = posixpath.normpath(unquote(link.path).lstrip('/')) if link.path else document, unquote(link.fragment)
    if path not in files and not any(f.startswith(path + '/') for f in files): return 'dead', f'{path} is not here or not in git, wanted a file or a folder that is both'
    if anchor and not path.endswith('.md'): return 'not checked', f'{path} has no headings'
    if anchor and anchor not in anchors(path): return 'dead', f'#{anchor} is not in {path}, wanted one of {", ".join(sorted(anchors(path)))}'
    return 'alive', ''


def targets(name):
    """where the links of a document lead, each once. What stands in code is no link, and code may go on in the next line, but not in the next item or row. &name; is a sign, &name without a semicolon a part of an address"""
    text = re.sub(r'(?<!\x60)(\x60+)(?!\x60)(?:(?!\n\s*(?:\n|[-*+|#>]|\d+[.)])).)+?(?<!\x60)\1(?!\x60)', '', prose(name), flags=re.S)
    return list(dict.fromkeys(re.sub(r'&#?\w+;', lambda m: html.unescape(m[0]), ''.join(m)) for m in LINK.findall(text)))


def links():
    files = {f for f in git('ls-files', '-z').split('\0') if f and (HERE / f).exists()}
    dead = 0
    for document in DOCUMENTS:
        found = targets(document)
        for target in found:
            state, why = on_the_web(target) if re.match('https?://', target) else in_git(document, target, files)
            if state != 'alive': print(f'{state}: {document}: {target}: {why}', flush=True)
            dead += state == 'dead'
        print(f'{document}: {len(found)} links', flush=True)
    if dead: sys.exit(f'{dead} dead, wanted 0')


def notes():
    app = release()
    version = app['version']
    entry = re.search(rf'^## {re.escape(version)} *\n(.*?)(?=^## |\Z)', read('CHANGELOG.md'), re.M | re.S)
    if not entry or not entry[1].strip(): sys.exit(f'CHANGELOG.md: {"nothing below" if entry else "no line"} "## {version}", wanted what changed in it')
    before = [t[1:] for t in git('tag', '--list', 'v*').split() if re.fullmatch(VERSION, t[1:]) and number(t[1:]) < number(version)]
    if not before: sys.exit(f'git: no tag of a version before {version}, wanted one to compare with: git fetch --tags')
    print(f'{entry[1].strip()}\n\n**Full Changelog**: {REPOSITORY}/compare/v{max(before, key=number)}...v{version}', flush=True)
    package = 'dist/' + app['url'].rsplit('/', 1)[1]
    create = ['gh', 'release', 'create', f'v{version}', package, '--title', f'{app["name"]} {version}', '--prerelease', '--verify-tag', '--notes-file', 'dist/notes.md']
    print('\n' + then('kit/skills/sensus-kit/scripts/release.py --tag', ['git', 'push', '--atomic', 'origin', 'HEAD:main', f'v{version}'],
                      f'tools/publish.py notes >dist/notes.md && {shlex.join(create)}', ['tools/publish.py', 'index', package]), file=sys.stderr)


def check_pictures(package, program):
    """A car that sees the index must already be able to get every picture. tools/picture_table.py puts each pack's name and 32 bytes of SHA-256 in the program."""
    where = 'pictures/list.json'
    try: listing = json.loads(read(where))
    except ValueError as e: sys.exit(f'{where}: {e}, wanted JSON')
    if not isinstance(listing, dict) or listing.get('format') != 1: sys.exit(f'{where}: wanted format 1')
    packs = listing.get('packs')
    if not isinstance(packs, list) or not packs: sys.exit(f'{where}: wanted a list of packs')
    listed = set()
    for i, pack in enumerate(packs):
        if not isinstance(pack, dict): sys.exit(f'{where}: wanted a pack at {i}')
        name, size, sha = pack.get('name'), pack.get('bytes'), pack.get('sha256')
        if not isinstance(sha, str) or not re.fullmatch('[0-9a-f]{64}', sha) or name != sha[:16]:
            sys.exit(f'{where}: pack {i}, name {name!r} and SHA-256 {sha!r} do not fit')
        if type(size) is not int or not 0 < size <= 4_000_000:
            sys.exit(f'{where}: {name}.pack has size {size!r}, wanted 1 to 4000000 bytes')
        if bytes.fromhex(sha) not in program: sys.exit(f'{package}: glance.exe has not the SHA-256 of {name}.pack, which {where} has: it was built with another list')
        listed.add(name)

    # A pack left out of the list still has its name in the program as a wide string.
    names = {name.decode('utf-16le') for name in re.findall(rb'((?:[0-9a-f]\0){16})\0\0', program)}
    if missing := listed - names: sys.exit(f'{package}: glance.exe has no name for {min(missing)}.pack, which {where} has: it was built with another list')
    if extra := names - listed: sys.exit(f'{package}: glance.exe has {min(extra)}.pack, which {where} does not have: it was built with another list')

    print(f'checking {len(packs)} public picture packs ...', flush=True)
    for pack in packs:
        address = f'{PICTURES}/{pack["name"]}.pack'
        agree(address, public(address, weigh), {'size': pack['bytes'], 'sha256': pack['sha256']})


def index(package):
    app = release()
    agree(package, {'name': package.name}, {'name': app['url'].rsplit('/', 1)[1]})
    try:
        with zipfile.ZipFile(package) as z:
            program, store, manifest = z.read('glance.exe'), json.loads(z.read('store.json')), configparser.ConfigParser(interpolation=None)
            manifest.optionxform = str                          # keeps the capitals of a key
            manifest.read_string(z.read('ManifestFile.ini').decode('utf-16'))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, zlib.error, configparser.Error) as e: sys.exit(f'{package}: {e}, wanted a package of make dist')
    agree(f'{package}: store.json', store, {k: app[k] for k in ('version', 'summary', 'author', 'ihu')})
    agree(f'{package}: ManifestFile.ini', {k: v.strip('"') for part in ('Common', 'Framework') if part in manifest for k, v in manifest[part].items()},
          {'PackageID': app['id'], 'ApplicationName': app['name'], 'ApplicationVersion': str(app['versionCode']), 'BuildVersion': f'v{app["version"]}'})
    whole, here = app_in('spappstore.json', read('spappstore.json'), app)
    there = app_in(PUBLIC_INDEX, public(PUBLIC_INDEX, lambda a: a.read()), app)[1]
    if app['versionCode'] <= there['versionCode']: sys.exit(f'app.conf: Version is {app["versionCode"]}, wanted more than {there["versionCode"]}, which {PUBLIC_INDEX} has')
    if number(app['version']) <= number(there['version']): sys.exit(f'app.conf: VersionName is {app["version"]}, wanted a later one than {there["version"]}, which {PUBLIC_INDEX} has')
    with package.open('rb') as f: weight = weigh(f)
    print(f'downloading {app["url"]} to compare it ...', flush=True)
    agree(app['url'], public(app['url'], weigh), weight)
    check_pictures(package, program)
    here.update(app | weight)
    (HERE / 'spappstore.json').write_text(json.dumps(whole, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'spappstore.json: {app["name"]} {app["version"]} ({app["versionCode"]}), {weight["size"]} bytes, SHA-256 {weight["sha256"]}, the same as the public file')
    print(then('git diff spappstore.json', ['git', 'commit', '-m', f'spappstore.json: {app["name"]} {app["version"]} for Homebrew', 'spappstore.json'],
               ['git', 'push', 'origin', 'HEAD:main'], 'tools/publish.py public') + '\nThat push reaches cars.')


def pushed():
    app = release()
    whole, here = app_in('spappstore.json', read('spappstore.json'), app)
    agree('spappstore.json', here, app)
    end = time.monotonic() + LAG
    while (there := app_in(PUBLIC_INDEX, public(PUBLIC_INDEX, lambda a: a.read()), app))[0] != whole:
        bad = differences(PUBLIC_INDEX, there[1], here) or [f'{PUBLIC_INDEX}: {json.dumps(there[0], ensure_ascii=False)}, wanted {json.dumps(whole, ensure_ascii=False)}']
        if time.monotonic() > end: sys.exit('\n'.join(bad) + f'\nstill so after {LAG} seconds: is spappstore.json committed and pushed to main?')
        print('\n'.join(bad) + f'\nGitHub can be five minutes behind: asking again in {PAUSE} seconds', flush=True)
        time.sleep(PAUSE)
    print(f'{PUBLIC_INDEX} is spappstore.json as it is here. Downloading {here["url"]} ...', flush=True)
    agree(here['url'], public(here['url'], weigh), {k: here[k] for k in ('size', 'sha256')})
    print(f'public: {app["name"]} {app["version"]} ({app["versionCode"]}), {here["size"]} bytes, SHA-256 {here["sha256"]}')


def main():
    match sys.argv[1:]:
        case ['links']: links()
        case ['notes']: notes()
        case ['index', package]: index(Path(package))
        case ['public']: pushed()
        case _: sys.exit(__doc__)


if __name__ == '__main__': main()
