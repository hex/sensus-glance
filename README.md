<img src="images/0x0000009A.png" width="112" alt="The icon: an arc of light around a road at night">

# Glance for the Sensus

Shows and logs what the car tells it. Read only. For the Volvo Sensus head unit (IHU, Windows Embedded Compact 7 with Qt 5.1).

**2026.12.3, simulator only.** 2026.12.2 ran in one car, an XC40 with an IHU 3.2. Its tile took taps, its full screen took none. This version logs the touches, to find out why.

![Three screens: a front left tyre that is low, the car parked at dusk with all closed, and the drive in the Comfort look](images/hero.webp)

All pictures here are the real page, drawn on a PC with example values.

The tile shows what is open, a tyre that is low, the range, the lowest tyre pressure and the fuel use. The full screen has more numbers and, behind its round button, a sheet with the raw ones and the state of each source: [What the page shows](#what-the-page-shows). Parked, the upper round button of the tile opens the part of it that the parked session needs, on the tile itself. Changes to the live readings go to a log, which copies itself to a USB stick. One button asks the engine for one more value, over the network inside the car: [Ask the engine](#ask-the-engine). The weather comes from the internet: [The weather](#the-weather).
This version is there to answer four questions about one car: which values does its unit give an app, what do the raw numbers mean, does the app keep running while CarPlay is open, and does the engine answer through the car's gateway?

> [!CAUTION]
> Unofficial software can damage the head unit; you use this at your own risk. Do not use it while driving.

## Install

You need [Homebrew](https://github.com/aaayd/SPAppstore) on the unit, an IHU 3.2, and about 500 MB of free space there. The download is about 170 MB. Do this while parked:

1. In Homebrew, open **Repositories**, tap **Add repository** and type `hex/sensus-glance`. **Discover**, on the same tab, lists it too.
2. Install **Glance** from the **Apps** tab.

New versions show up there as updates. With **Update in the background** in Homebrew's settings, which is off at first, the car installs them by itself when it starts. Each one is the full download again.

Without internet in the car, Homebrew also installs from a stick (**Repositories**, **Install from USB**), but takes only a `.vbf` there. Its own `tools/deploy-vbf.py` makes one out of the unzipped package, for this app one of 188 MB, and Homebrew wants three times that as free space. This way worked in one car, an XC40 with an IHU 3.2. Nobody has tried the download over the internet in a car yet.
[What changed in each version](CHANGELOG.md).

## The parked session, about 10 minutes

All doors, the tailgate, the windows and the roof are shut, and an empty USB stick is in the car.

1. Open Glance and tap the lower part of the tile for the full screen, then the round button at its top right for the sheet. Once the pictures are there the sheet has four parts, and what follows is in **Diagnostics**. Leave that open until the **Position** line no longer says "Asked, nothing yet", which takes a little over half a minute at most, see [Left out](#left-out). Then take a photo: the lines from **Live values** to **Position** say what the unit gives. If the full screen takes no taps, use the upper round button of the tile instead: it opens the same lines, **All is shut now**, **Ask the engine** and the marks for steps 2 to 5 and 8. It has no speed: if the car does not count as standing yet, the **Engine** line says so, and you tap again later. The four pressures and the line about the run before are only on the full screen.
2. Tap **All is shut now**. The app needs this once, because nobody has written down which number means shut. If it answers "Not kept: the car does not give the doors", the unit gave none, or ten zeros, which the app takes for not filled in: the `[more]` line of the log has them.
3. Open one door, tap **Door**, wait three seconds, shut it. Do the same with each door, then with the windows, the tailgate and the roof (**Other**). Write down which one you opened and what the app calls it: its "Door 1" may be any of your doors. The headline behind the sheet names a corner instead, and takes Door 1 for the front left, 2 for the front right, 3 for the rear left and 4 for the rear right: write down whether that is so.
4. With your foot on the brake, stay ten seconds each in P, R, N and D, and tap **Gear** after each change.
5. Turn the light switch one step at a time and tap **Lights** after each.
6. Close the sheet and tap **Tyres**, which then shows all four. Compare them with the car's own display, corner by corner.
7. Open CarPlay for two minutes, then Glance again. Compare the line about the run before with your photo: the first of the sheet, or the one beside **Ask the engine** in **Diagnostics**. If it has another time now, the unit ended the app meanwhile, in good order or without a word. If nothing has changed, the app kept running or the unit held it, and the log says which. After the car was off, the line always says "without a word": only a change counts.
8. Stay parked, with **Diagnostics** open. When the **Position** line says "It comes" and a speed of 0 is shown, tap **Ask the engine**. Wait until the **Engine** line no longer says "Asked, nothing yet", half a minute at most, and take a photo of it.
9. Wait 15 seconds and take the stick out.

## The drive

The driver drives, a passenger does the rest.

1. Put the stick in, open Glance and leave it on the full screen for five minutes. The passenger looks whether the road moves smoothly, then opens **Diagnostics** in the sheet, compares the speed with the car's, and taps a mark when something happens.
2. Open CarPlay for at least ten minutes.
3. Park, open Glance again and read the line about the run before, as in step 7 above. Wait 15 seconds and take the stick out.

## What the page shows

A tap on the lower part of the tile or on its round button opens the full screen. The headline has what matters first: a tyre with less than 2.25 bar, then what is open. With several low tyres the picture shows the lowest. A tap on **Tyres** shows all four pressures. A tap on one of them shows the lowest again, and for three seconds which wheel you tapped.

<img src="images/clip.webp" width="480" alt="A clip: the car is parked, the front left door opens and shuts, then the car drives off and the road moves">

The round button at the top right of the full screen opens the sheet. **Overview** has the numbers in large type, **Appearance** the four looks for the drive, **Diagnostics** the numbers as the car gives them, the state of each source of them, the marks for the log and **Ask the engine**, and **Profile** the car itself. The upper round button of the tile is there until the car drives, which counts from 3 km/h, and again after it has stood for 20 seconds. It opens the lines, the marks and the two large buttons of **Diagnostics** without the full screen. Until the pictures are there the sheet is one page, with Diagnostics and a button for each look:

| Look | Its large number |
|---|---|
| **Comfort** | the turbo pressure, or the fuel use now while that is not known |
| **Eco** | the fuel use now |
| **Polestar** | the turbo pressure, or the average fuel use while that is not known |
| **Off Road** | the heading |

![The four looks: Comfort, Eco, Polestar and Off Road](images/looks.webp)

Choose the colour of the car in the sheet, under **Appearance**: White, Blue, Graphite or Sage. White is the car of the pictures. The others lie over it and are not Volvo's exact paints.

The app keeps your choice. It does not follow the car's own drive mode, which it does not know. Nothing gives it the turbo pressure or the temperatures of the coolant and the gearbox yet.

With pictures enabled, open the round button and tap **Profile**. Use the arrows to choose the model, trim and paint. Changing the model clears the trim. Model and trim are saved labels. Paint changes the existing XC40 picture.

On supported units the app asks Sensus at its start for ten configuration codes and reads the tenth character of the vehicle identification number (VIN) for the model year. A dash means no reading. Codes are shown as received, 0 and 255 too. Only a 0 for the driver display counts as no reading: another app found that a unit says so until it knows better. What is missing the app asks for again after a second, four times in all. We have no verified table to turn the codes into model or trim names. The app writes neither the VIN, the year nor the codes to disk or the log. Only the manual choices are saved in `data/profile` and `data/paint`. This has only been tested in the simulator.

The pictures come step by step, so that a unit with little memory keeps a page that works:

1. The page is plain at first. It has the same numbers.
2. The pictures come when every source has been asked and less than 70 % of the unit's memory is in use.
3. The road moves with the car's speed once the pictures have been on the screen for ten seconds, again below 70 %.

From 85 % on, the app goes back one step and waits at least a minute before it tries again.

Which tyre, door and window is at which corner is the order of another Volvo, and nobody has checked it in this car. It is in one place, `order` in `qml/Car.qml`.

## Ask the engine

A tap on **Ask the engine** makes one network connection, inside the car: to the car's gateway at `198.18.32.1`, port 13400 (DoIP, ISO 13400). Over it the app asks the engine one standard question, the absolute pressure in the intake manifold (`22 F4 0B`), and closes it.
Nobody has published that the gateway answers a head unit. This is there to find out.

The app asks only while it knows that the car stands still: its speed, which it works out from the position, must be known and 0. Without a position, in a garage for example, it does not ask. It ends the check if the car begins to move, if the speed is no longer known, or if the app leaves the screen.
It never asks by itself, and never again without another tap. It does not change the unit's firewall: if that blocks the connection, the line says so and the check is over.

| The Engine line | Means | State |
|---|---|---|
| `No network, error 126` | the unit's network functions are missing or do not start | 0 |
| `Blocked by the unit, error 10013` | the unit's firewall does not let the app connect | 1 |
| `Gateway not reached, error 10060` | no connection: refused, or none after 5 s | 2 |
| `Reached, but closed before admission` | connected, but no valid answer on whether the gateway admits the app | 3 |
| `Not admitted, code 0x02` | the gateway refuses the app. The codes are those of ISO 13400 | 4 |
| `Admitted, but no valid reply` | the engine did not answer, or with something else | 5 |
| `Refused by the engine, code 0x31` | the engine does not give the value. The codes are those of ISO 14229 | 6 |
| `Manifold pressure 101 kPa, absolute` | the answer: around 100 with the engine off, less when it idles | 7 |
| `Not asked: ...` or `Ended: ...` | why the app did not ask, or stopped before the answer | |

## The weather

The app asks [Open-Meteo](https://open-meteo.com/) for the weather where the car is, so that the page can show the sky and the light that are really outside, and the temperature.
**What goes out:** the position in tenths of a degree, which is about ten kilometres, and nothing else about you or the car. No key and no name. As with any connection, the request shows the internet address it comes from.
**When:** only while the app is on the screen, for the first time some ten seconds after its pictures, then every 30 minutes, or 5 minutes after a failure. Without a position it does not ask.
**How:** the app first asks the unit to let it reach `api.open-meteo.com`, and gives that back after each request. The connection is encrypted, and the app checks that the server is the right one. If the unit's firewall blocks the lookup of the name or the connection all the same (error 10013), the app adds a rule there, once in a run, and asks again. The rule is for this app only, for HTTPS (TCP 443) and the lookup of names (UDP 53), and it goes when the app ends. If that does not help either, the weather stays unknown. Whether any of this works in a car is not known yet.

The page shows no weather that is more than two hours old. Day, dusk and night on the page go by the sun, and dusk is the half hour before and after sunrise and sunset. Their times come with the weather. While there is none, the app works out the hour by itself, from the position and the time of the satellites. Without a position the page shows dusk, or night when the car says that it is night.
The app also works out where the moon stands and its phase, in the same way.

| The Weather line | Means | State |
|---|---|---|
| `No network, error 126` | the unit's network functions are missing or do not start | 0 |
| `api.open-meteo.com not found, error 11001` | mostly: the unit is not online | 1 |
| `Blocked by the unit, error 10013` | the unit's firewall does not let the app connect | 2 |
| `Not reached, error 10060` | no connection, or none in time | 3 |
| `No safe connection, error 54` | the server did not prove who it is, or the unit's clock is wrong. The number is BearSSL's | 4 |
| `Refused, status 429` | the service answered, but with no weather | 5 |
| `Answer not understood, error 0` | cut short, too long, of another form, or with a value that cannot be, such as 100 °C | 6 |
| `Data by Open-Meteo.com, CC BY 4.0` | the weather is there | 7 |

![The car parked by day, in rain, at dusk and in snow at night](images/weather.webp)

Weather data by [Open-Meteo.com](https://open-meteo.com/), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## The log

`Glance.log` on the stick is the last run, `Glance-before.log` the one before it. Each line begins with the seconds since the unit started. The position is never written down, and neither is the speed that the app works out from it. Nor is anything of the VIN, the model year or the codes of the equipment. The `[live]` numbers have the car's own average speed. A tap on **Ask the engine** while the car moves is written down as that.

| Line | Means |
|---|---|
| `[live] 0:2 4:0 5:1 1 1 1 ...` | the raw numbers have changed. A number before a colon is the place of the first byte after it |
| `[mark] 3 Door at 14:02:31 UTC: ...` | a tap on **Door**, with all raw numbers of that moment |
| `[touch] full screen: touch begins` | the window has got a finger. Then `touch ends`, or `touch taken back` when the touch was ended from outside the page, as for a swipe that the unit keeps for itself. `mouse down` and `mouse up` mean the same for a unit that sends a mouse |
| `[touch] full screen, the page: openSheet pressed` | what on the page has the finger, and `tapped` once the finger has left it on the same control: without that line it was moved away or taken back. `nothing at 300,500`: no control is at this place of the screen. For a finger beside the open tile the log does not say where it was. This line can come twice for one finger |
| `[touch] open tile: no more lines of this kind in this run` | 100 lines are the most in a run, for the open tile and for the full screen by themselves |
| `[gateway] state 7, error 0, code 0x62, kPa 101, 53 ms` | how a check of the engine ended: the state from [the table above](#ask-the-engine), the unit's error, the last code of the gateway or the engine, the pressure, and how long it took. `-` is none |
| `[weather] the unit's leave: given, 0` | what the unit said when the app asked it to let the weather through, and its own number for it |
| `[weather] the unit's firewall: open for this app` | the connection was blocked, and the app has added its rule. `refused` or `cannot be asked`: there is none, with the step that failed and the unit's number for it |
| `[weather] state 7, error 0, status 200, 900 ms` | how a request ended: the state from [the table above](#the-weather), the error, the server's status, and how long it took |
| `[scenery] Up to step 1: memory in use 52 % of 1024 MB` | the page has its pictures (step 1), or may move the road (step 2). `waits` and `Back to step`: too much memory is in use |
| `[scenery] The pictures: 10 s on the screen, ...` | they have stood, and their mark is gone. `The moving road` has the same line |
| `[scenery] 24 frames a second while the road moves: ...` | how smooth the road is, every ten seconds that it moves |
| `[road] comfort-day: 2 sheets, 0 of them were there, 900 ms` | the app has unpacked the pictures of one road, and how long that took |
| `[alive] hidden, 610 s after ...` | the app runs. It writes this every ten seconds, also behind CarPlay |
| `[alive] The app was stopped for 62 s` | the unit held the app and let it go on |
| `[alive] A call of the car has not come back for 30 s: the app ends` | a function of the unit did not answer, the page stood still, and the app ended itself |
| `[before] The run before ended without a word: ...` | the unit ended the app, the app failed, or the car went off. The rest of the line is the last `[alive]` line of that run |
| `[before] The run before ended in good order: ...` | the unit closed the app and told it so. The rest of the line is when that was |

What the numbers are, as read in one IHU 3.0:

| Source | Bytes |
|---|---|
| `live` | 0 light, 4 night, 5 to 8 tyre states, 12, 16 and 20 units of fuel use, speed and distance (4, 2 and 2: unknown), 24 average fuel use, 28 average speed, 32 fuel use now, 36 range |
| `more` | 0 to 4 doors and tailgate, 5 to 8 windows, 9 roof, 10 and 11 climate, 12 air, 13 not known |
| `settings` | the four tyres, 0.025 bar each, and the fuel use now and on average |

### Left out

Before the app asks a source for the first time in a run, it leaves a mark on the disk, and deletes it when the answer has come. If the app ends while the mark is there, the next runs leave that source out, until you install another version. A function of the unit that has not come back after 30 seconds is such an end: the app ends itself.

The position is asked for once, and the unit then sends it when it has one, so its mark stays until the first one has come. If two runs in a row end before that, the next runs have no position and no speed. One alone may be the car that was switched off. If none has come after 30 seconds, the app stops waiting and the **Position** line says "Asked, nothing in 30 s": there is no position and no speed until the app starts again.

**Ask the engine** has a mark at every tap, from before the connection until the check is over. If the app ends during a check, the next runs do not ask the engine, and the **Engine** line says so.

**The weather** has a mark for the first request of a run, until that request is over. If two runs in a row end meanwhile, the next runs have no weather.

**The pictures** and **the moving road** have a mark each, until they have been on the screen for ten seconds. The time that the page needs to load them does not count. If two runs in a row end before that, the next runs go without them, until you install another version.

What the marks do not catch:

- A later question. If the app ends in one, no mark is there: the next run asks that source again and may end the same way.
- Which source it was. After two ends under the position's mark it is the position that the next runs leave out, whatever ended the app. The same goes for the engine during a check.

## Not known yet

- Whether an IHU 3.2 gives any of this. The facts come from one car with an IHU 3.0. On a 3.0 the app asks nothing, and says so. It takes a 3.1 for a 3.2.
- Whether the car's gateway lets a head unit ask the engine, and whether the unit's firewall lets an app reach it.
- Whether the unit lets the app reach the internet after it was asked to, and if not, whether the app's own rule in the firewall helps.
- Which tyre, door and window is which, and in which unit the range is.
- Whether the unit has the memory and the speed for the pictures and the moving road, and whether it loads a typeface from a file.
- Whether 0.025 bar is right for this car. The raw number is beside each pressure. 0 and everything over 160 count as unknown, and a tyre with less than 1 bar as low.
- Whether a car can give 0 for every door, window and the roof when all are shut. The app takes ten zeros for values that are not there yet, and shows a dash.

## Building

Linux with clang, lld, llvm, make and uv; ImageMagick for the icons.

    git submodule update --init     once, for the kit
    make test          builds, then runs it in the simulator: every line must say PASS
    make run           by hand in the simulator, which has no car: it prints PROBLEM where the app looks for one
    tests/car_sim.py build/pkg/glance.exe --id 0x9A      by hand, with a car
    make dist          dist/: the package as a zip

The build, the view program and the simulator are [sensus-kit](https://github.com/AYastrebov/sensus-kit), pinned in `kit/`.

## Licences

This app: MIT, Copyright (c) 2026 hex, `LICENSE`. That does not cover the pictures of the car in `qml/` and `images/`. Image models made them from pictures in Volvo's own configurator, and the design, the name and the badge they show are Volvo's. This is a hobby project: Volvo has nothing to do with it and has not approved it. Other people's parts: `THIRD-PARTY.md`. `tests/car_sim.py` and the four `*_sim.py` beside it are built on the kit's simulator and are GPL 3.0 only, as that is (`tests/LICENSE-GPL-3.0.txt`); they are not in the package.
