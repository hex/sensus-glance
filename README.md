# Car Data for the Sensus

Shows and logs what the car tells it. Read only. For the Volvo Sensus head unit (IHU, Windows Embedded Compact 7 with Qt 5.1).

**0.1.0-beta, simulator only.** Nobody has tried it in a car yet.

The tile shows the tyre pressures, the range and what is open. The full screen also has the speed, the raw numbers and the state of each source. All changes go to a log, which copies itself to a USB stick. One button asks the engine for one more value, over the network inside the car: [Ask the engine](#ask-the-engine). The weather comes from the internet: [The weather](#the-weather).
This version is there to answer four questions about one car: which values does its unit give an app, what do the raw numbers mean, does the app keep running while CarPlay is open, and does the engine answer through the car's gateway?

> [!CAUTION]
> Unofficial software can damage the head unit; you use this at your own risk. Do not use it while driving.

## Install

With [Homebrew](https://github.com/aaayd/SPAppstore) on the unit: **Repositories**, **Add repository**, type `hex/sensus-apps`, **Add**, then the **Branch** button under it and `beta`. Then **Apps**, **Car Data**, **Install**, while parked.
The package of each version is also on the [releases](../../releases) page, as the zip that Homebrew takes. [What changed in each version](CHANGELOG.md).

## The parked session, about 10 minutes

All doors, the tailgate, the windows and the roof are shut, and an empty USB stick is in the car.

1. Open Car Data and tap **Full screen**. Leave it open until the **Position** line no longer says "Asked, nothing yet", which takes a little over half a minute at most, see [Left out](#left-out). Then take a photo: the lines from **Live values** to **Position** say what the unit gives.
2. Tap **All is shut now**. The app needs this once, because nobody has written down which number means shut. If it answers "Not kept: the car does not give the doors", the unit gave none, or ten zeros, which the app takes for not filled in: the `[more]` line of the log has them.
3. Open one door, tap **Door**, wait three seconds, shut it. Do the same with each door, then with the windows, the tailgate and the roof (**Other**). Write down which one you opened and what the app calls it: its "Door 1" may be any of your doors.
4. With your foot on the brake, stay ten seconds each in P, R, N and D, and tap **Gear** after each change.
5. Turn the light switch one step at a time and tap **Lights** after each.
6. Compare the tyre pressures with those of the car's own display.
7. Open CarPlay for two minutes, then Car Data again. Compare the first line of the full screen with your photo. If it has another time now, the unit ended the app meanwhile, in good order or without a word. If nothing has changed, the app kept running or the unit held it, and the log says which. After the car was off, the line always says "without a word": only a change counts.
8. Stay parked. When the **Position** line says "It comes" and a speed of 0 is shown, tap **Ask the engine**. Wait until the **Engine** line no longer says "Asked, nothing yet", half a minute at most, and take a photo of it.
9. Wait 15 seconds and take the stick out.

## The drive

The driver drives, a passenger does the rest.

1. Put the stick in, open Car Data and leave it on the full screen for five minutes. The passenger compares the speed with the car's, and taps a mark when something happens.
2. Open CarPlay for at least ten minutes.
3. Park, open Car Data again and read the first line, as in step 7 above. Wait 15 seconds and take the stick out.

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
**How:** the app first asks the unit to let it reach `api.open-meteo.com`, and gives that back after each request. The connection is encrypted, and the app checks that the server is the right one. It adds no rule to the unit's firewall: if that blocks the connection, the weather stays unknown. Whether the unit lets it through has not been tried in a car.

The page shows no weather that is more than two hours old. Until there is one, and without one, the light on the page follows the car's own day and night.
The app works out by itself where the moon stands and its phase, from the position and the time of the satellites.

| The Weather line | Means | State |
|---|---|---|
| `No network, error 126` | the unit's network functions are missing or do not start | 0 |
| `api.open-meteo.com not found, error 11001` | mostly: the unit is not online | 1 |
| `Blocked by the unit, error 10013` | the unit's firewall does not let the app connect | 2 |
| `Not reached, error 10060` | no connection, or none in time | 3 |
| `No safe connection, error 54` | the server did not prove who it is, or the unit's clock is wrong. The number is BearSSL's | 4 |
| `Refused, status 429` | the service answered, but with no weather | 5 |
| `Answer not understood, error 0` | cut short, too long or of another form | 6 |
| `Data by Open-Meteo.com, CC BY 4.0` | the weather is there | 7 |

Weather data by [Open-Meteo.com](https://open-meteo.com/), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## The log

`CarData.log` on the stick is the last run, `CarData-before.log` the one before it. Each line begins with the seconds since the unit started. The position is never written down, and neither is the speed. A tap on **Ask the engine** while the car moves is written down as that.

| Line | Means |
|---|---|
| `[live] 0:2 4:0 5:1 1 1 1 ...` | the raw numbers have changed. A number before a colon is the place of the first byte after it |
| `[mark] 3 Door at 14:02:31 UTC: ...` | a tap on **Door**, with all raw numbers of that moment |
| `[gateway] state 7, error 0, code 0x62, kPa 101, 53 ms` | how a check of the engine ended: the state from [the table above](#ask-the-engine), the unit's error, the last code of the gateway or the engine, the pressure, and how long it took. `-` is none |
| `[weather] the unit's leave: given, 0` | what the unit said when the app asked it to let the weather through, and its own number for it |
| `[weather] state 7, error 0, status 200, 900 ms` | how a request ended: the state from [the table above](#the-weather), the error, the server's status, and how long it took |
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

**The weather** has a mark for the first request of a run, until that request is over. If the app ends meanwhile, the next runs have no weather.

What the marks do not catch:

- A later question. If the app ends in one, no mark is there: the next run asks that source again and may end the same way.
- Which source it was. After two ends under the position's mark it is the position that the next runs leave out, whatever ended the app. The same goes for the engine during a check.

## Not known yet

- Whether an IHU 3.2 gives any of this. The facts come from one car with an IHU 3.0. On a 3.0 the app asks nothing, and says so.
- Whether the car's gateway lets a head unit ask the engine, and whether the unit's firewall lets an app reach it.
- Whether the unit lets the app reach the internet after it was asked to.
- Which tyre, door and window is which, and in which unit the range is.
- Whether 0.025 bar is right for this car. The raw number is beside each pressure. 0 and everything over 160 count as unknown, and a tyre with less than 1 bar as low.
- Whether a car can give 0 for every door, window and the roof when all are shut. The app takes ten zeros for values that are not there yet, and shows a dash.

## Building

Linux with clang, lld, llvm, make and uv; ImageMagick for the icons.

    git clone --recursive https://github.com/hex/sensus-car-data
    make test          builds, then runs it in the simulator: every line must say PASS
    make run           by hand in the simulator, which has no car: it prints PROBLEM where the app looks for one
    tests/car_sim.py build/pkg/cardata.exe --id 0x9A      by hand, with a car
    make dist          dist/: the package as a zip

The build, the view program and the simulator are [sensus-kit](https://github.com/hex/sensus-kit), pinned in `kit/`.

## Licences

This app: MIT, `LICENSE`. Other people's parts: `THIRD-PARTY.md`. `tests/car_sim.py` and the three `*_sim.py` beside it are built on the kit's simulator and are GPL 3.0 only, as that is; they are not in the package.
