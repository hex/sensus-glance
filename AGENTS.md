# Glance

A tile app for Volvo Sensus head units (IHU): Windows CE 7 on ARM, Qt 5.1.0, 768x1024 portrait. PackageID `0x0000009A`: never change it.
**Read `kit/AGENTS.md` first**: the kit (`kit/`, a pinned submodule of sensus-kit) has the view program, the build, the simulator, and the rules that keep a unit working. They hold here.

**The pictures of the car are not under the MIT licence**: they were made from Volvo's own pictures. README (Licences) and `THIRD-PARTY.md`, which is in the package, say so: keep that true when the pictures change.

## Layout

- `qml/main.qml`: the page. `import QtQuick 2.0` and ES5 only. `Button.qml` comes from `kit/qml`; a file of the same name here would replace it. The top of the file describes its root properties, which `host/app.c` sets, and its signals.
- `qml/Maths.js`: sine, cosine, power and the rest of a division, from what the unit's JavaScript engine gets right.
- `host/`: the program's side: `page.def` names the page's signals and the function for each.
  - `app.c`: the moments of `kit/host/tile.h` (`on_start`, `on_beat`, ...), the marks, `data\shut`, and what the page is told.
  - `sources.c`: the only file that calls the car's functions in the unit's DLLs, and the only one that starts `permit.c`, `firewall.c`, `weather.c` and `fetch.c`. One table, a row for each source, each with one state.
  - `permit.c`, `https.c`, `weather.c`, `fetch.c`: the app's only connections to the internet, one at a time: the unit's leave for `https://api.open-meteo.com:443/` or `https://raw.githubusercontent.com:443/`, then one request over TLS 1.2 (`third_party/bearssl`), checked against the two roots in `weather_roots.h`. `https.c` is that connection and keeps its state in an object that its caller owns; `weather.c` and `fetch.c` say what is asked and how long it may take. `firewall.c` opens the unit's firewall for both when that refuses a connection. `weather_answer.c` reads the weather's answer, and `fetch.c` gives a pack to `packs.c` as it comes.
  - `decode.c`, `motion.c`, `sky.c`, `moon.c`: raw bytes to values, positions to a speed and a heading and whether the car's own fit them, the sun to an hour, and where the moon stands. No Windows in them, nor in `weather_answer.c`.
  - `scenery.c`, `road.c`, `jpeg.c`: how much of the pictures the page may show, one step after the other, each under a mark until it has stood; and a road's sheets, unpacked into bitmaps, for the page now or ahead of the next drive. The page says which road (`wantsRoad`, `roadAhead`, which `app.c` gives to `scenery.c` and `packs.c`), `scenery.c` when, and `road.c` which roads stay on the disk.
  - `pictures.c`, `webp.c`, `provider.c`: pictures that the package does not have, WebP files in packs in `data\pictures`: the list of them, a file's bytes to points (`third_party/libwebp`), and Qt's way to them, `image://glance/<name>`. `provider.c` is a table of six functions that Qt takes for its own class, and says which registers they need. The page asks for them in `qml/Picture.qml` alone. In the place of a picture that cannot be had it gets a clear point of 1 by 1, and `there` and `lost` go by that: a scene without its main picture is the plain ground, a road without one of its sheets the still one. Qt keeps by its address what it was given, that point too: a damaged pack is fetched again at once, but its pictures come with the next start of the app at the latest.
  - `packs.c`: which of the packs are on the disk, which comes next, and how one gets there: whole and with the SHA-256 of the list, or not at all, and only while the pack and 600 MB beside it are free. It comes from `fetch.c`, or from a USB stick: every 10 s while packs are missing and none is on its way `packs.c` looks there for the folder `Glance-pictures`, with the same files. At the start all goes that the list does not name with that size. A pack whose picture fails has its SHA-256 counted again, once in a run, and goes when that is another: a power cut can leave a file with the right size and other bytes.
  - `mark.c`, `keep.c`: the marks and the small files in `data\`.
  - `touch.c`: which touches the window gets, and what on the page has them, for the log. Every area of the page that takes a finger says so with `root.felt`: `Press.qml` does it for all controls, by the `objectName` of the item around it.
  - `life.c`: the second thread, which writes down that the app lives (`data\alive`), and ends the app when a call of the car has not come back after 30 s.
- `app.conf`: name, ID and version, for the manifest and the program.
- `images/0x0000009A.png`: the icon, as Homebrew's list shows it. `kit/tools/ihu-icons.py images/0x0000009A.png icons` makes the four in `icons/` from it.
- `tests/run.py`: the program in the simulator and the page in the PC's Qt, with `kit/sim/ihu_app.py`. `tests/car_sim.py` is that simulator with a car's DLLs in it, `tests/weather_sim.py` Open-Meteo and the server of the pictures, `tests/permit_sim.py` the unit's leave, `tests/firewall_sim.py` its firewall and `tests/provider_sim.py` the thread of Qt that asks for pictures, without a socket on the PC (all GPL-3.0-only); `kit/sim/ihu-tile-sim.py` alone has no car signals.
- `tools/pictures.py`: copies the pictures and typefaces that `qml/` names out of the mock of the look, which is not in this repository.
- `tools/picture_table.py`: makes the list of the packs and their pictures, `pictures/list.json`, into the tables that `pictures.c` compiles in: names, sizes, SHA-256 and roads. The build runs it, and it refuses a list with a mistake.
- `tools/publish.py`: the links in the documents, and the steps of a release that follow the build: see Release. `tests/run.py` has no part for it, because it needs the network.
- `kit/`: never edit it here. Change the kit in its own repository, then move the pin: `git -C kit fetch && git -C kit checkout <commit> && git add kit`.

## Rules of this app

- Read only: it calls nothing that changes the car, and nothing that changes the unit but for the one rule of the firewall below, which ends with the app.
- A new call of the car goes through a row in `sources.c`, so that its first call in a run has a mark on the disk before it (`data\asking-<source>`) and it is left out on a unit where `unit_car_calls()` says no. The weather's row has a mark for the first request of a run, and so has that of the packs (`data\asking-packs`), but only until the first byte of an answer: a pack can take minutes, and a car that is switched off then has not failed. Qt has the image provider under a mark too, `data\asking-provider` (`provider.c`). One run that ended under a mark is enough to leave a source or the provider out, but two in a row for the position, the weather and the packs (`ends_most`), and for the pictures, the moving road and its unpacking (`scenery.c`).
- Nothing connects to the car's gateway, 198.18.32.1 port 13400: two owners of an IHU 3.2 report that it closes every connection from the unit, and one that a read through the OBD port kept remote start off until the next drive.
- Two addresses are allowed, and `permit.c` can name no others to the unit. Ask the maintainer before a third, or anything about the car, goes out.
  - `api.open-meteo.com`: the weather, for the position in tenths of a degree, only while the page is on the screen, every 30 minutes, 5 after a failure.
  - `raw.githubusercontent.com`: the packs of pictures that are missing on the disk, `/hex/sensus-glance-pictures/main/<name>.pack`, one after the other, whether the page is on the screen or not. The request says nothing about the app or the car, but which road comes first tells the server its hour and weather. 5 minutes of rest after a connection that failed, and after three packs in a row that the server refused; a refused one is not asked for again in that run. When all are there, nothing is asked. The weather goes first, and waits at most for the pack in hand.
- One rule of the unit's firewall is allowed, `firewall.c`: only after the lookup or the connection of the weather or of a pack was refused with 10013, once in a run for both together, only for this program, TCP 443 and UDP 53, in a dynamic session that ends with the app. Nothing wider, also not as a fallback. Ask the maintainer before any of that changes.
- The position stays inside `sources.c`: not in the log, a mark, a file, or the page. Other apps can read the log. Two exceptions: the request for the weather has it in tenths of a degree, and the page gets the moon's place in whole degrees, which must not go into the log. Nor may the hour in a road's name: when it changes tells the position by the sun, so `road_told` in `road.c` gives the log the look alone, and `road_silent` keeps a road that differs in hour or weather only out of it, but for an error. The unit sends it with the car's own speed too, where `moves` drops it. `provider.c` gives the log no name of a picture, a road or a pack, not in an error either, and gives Qt a clear point in the place of a picture that cannot be had: of a null picture Qt itself writes the name into the log.
- The log never says which pack is fetched or damaged, and never the size or the time of one: the size tells its road, the road that comes first has the hour in its name, and that tells the position. So it has no line for a pack that comes, no more than how many of how many are there at the start, and the megabytes and the time of several together, once all still pictures are there and once everything is (`tell` in `packs.c`). A failure has its state, error and status.
- The speed and the heading are for the page only: not in the log, a mark or a file, which have the state of their source and no more. Two things beside that state: the log has the way by the car's own numbers as a percentage of the position's, never a way itself (the line comes when the position's way reaches 1500 m, so its time tells the mean speed until then: the maintainer allows that), and `data\told` has a yes or a no each for whether the car has said another number than 0 and whether its numbers fit, for the version that found them. The car's own (`MOTION`) are shown only while `told_weigh` in `motion.c` believes them, because nobody has seen their units in a car. Its 0 is the exception, `stands` in `motion.c`: 0 is 0 in every unit.
- The VIN: `model_year` in `sources.c` reads its tenth character, for the model year, and nothing else of it. The page gets the year and the codes of the car's equipment; the log, a mark and a file get neither of them, nor any part of the VIN. The library's own copy of the VIN stays in the app's memory: the app does not wipe it. Ask the maintainer before more of it is read, or anything of it goes elsewhere.
- The page shows an unknown value as a dash, never as 0 or as the last one known.
- No item inside a `MouseArea`: in the unit such an area says `pressed` and never `clicked`, and the touch goes to what lies below it. The log of an XC40 with an IHU 3.2 showed it. In Qt 5.1 a `MouseArea` looks at the touches on its children first. A Qt built without drag and drop, as the unit's seems to be, then presses the area twice, and the area refuses the second press. `Press.qml` therefore gives its light `parent: press.parent`, and `fits` in the tests refuses an item inside. Qt 6 does not lose the touch, and Qt 5.1.1 only with `drag.filterChildren: true` on the area and real touches, not a mouse.
- No file in `qml/` uses `Math.sin`, `cos`, `tan`, `log` or `pow`, or `%` on a number that may have a fraction or more than 32 bits: once the unit's engine (V8 3.15.2) has compiled a function that runs often, they come out wrong. [sensus-apps](https://github.com/Enzo-Amorim/sensus-apps/tree/main/nearby) found that in an ARM emulator. `Maths.js` has what the page needs, and the `qml` part of the tests refuses the others.
- lysviewv2.0, car-data, car-to-ha and SPAppstore may be read for facts only: their licences do not fit this app's MIT.

## Build and test

```sh
git submodule update --init      # once per clone
make test                        # every part must say PASS, some 5 minutes; ONLY="page killed" for some, ONLY=page-tile for one of the four parts of the page; pictures in build/test
make test KIT=../sensus-kit      # against a kit that is being changed
make run                         # by hand in the simulator
```

`ONLY=` takes the names in `JOBS` and `PAGES` of `tests/run.py` and those of the kit's checks (`usual` in `kit/sim/ihu_app.py`). They are not the names of the functions: `road_wishes` is `road-wishes`, and `ONLY=road` runs another part, which can pass with and without your change. See the part fail once before you believe its PASS.

A pass says nothing about a car: say "simulator only" of a version until somebody reports a run in a car, with the IHU version.

## Release

`kit/skills/sensus-kit/scripts/release.py` has the steps and checks them: version in `app.conf`, `CHANGELOG.md`, tests, a tag `v<VersionName>`, the package. Ask the maintainer before a tag is pushed or a package goes to the store.

`tools/publish.py` has the steps around it. It checks, writes `spappstore.json` and prints the next command, and never pushes, tags, commits or makes a release itself. In this order, on a branch that contains `origin/main`, whatever its name:

1. `tools/publish.py links`: the links in `README.md`, `CHANGELOG.md`, `THIRD-PARTY.md` and this file lead somewhere. A site that refuses robots counts as not checked.
2. `tools/publish.py notes`: the text of the release out of `CHANGELOG.md`, and the commands of the next step. It refuses a version in another form and a missing heading, which `release.py` lets through, so it comes before the tag.
3. `release.py --tag`, then `git push --atomic origin HEAD:main v<VersionName>`, then `gh release create`, as a pre-release. The two lines that `release.py` prints at its end are for the apps in `sensus-apps`: go on here instead.
4. `tools/publish.py index dist/glance-<VersionName>.zip`: writes `spappstore.json`, but only when the release is public and its package is byte for byte this zip, the zip says what `app.conf` says, and `Version` is higher than in the public index. Then come the commit and the push, which reaches cars.
5. `tools/publish.py public`, after that push: the public index is the one from here, and the package at its address has that size and SHA-256. GitHub can be five minutes behind, so it asks again for six.

`VersionName` is `YYYY.M.PATCH`: the year, the month without a zero in front, and a number that begins at 1 in each month. It has no `-beta`, unlike the kit's own rule: `CHANGELOG.md`, the README and the summary in `app.conf` say whether a car has run a version. `Version` goes up by one with every release.

The store is this repository itself: Homebrew on the unit reads `spappstore.json` from `main`. The package is too large for a file in git, so it is an asset of the GitHub release, and the index has its full address, its size and its SHA-256. The release comes first, then the index that names it: a push of the index reaches cars.
