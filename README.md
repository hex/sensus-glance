<img src="images/0x0000009A.png" width="112" alt="The icon: an arc of light around a road at night">

# Glance for the Sensus

Shows and logs what the car tells it. Read only. For the Volvo Sensus head unit (IHU, Windows Embedded Compact 7 with Qt 5.1).

**No car has run this version yet**, simulator only. A test build a little older than it ran in one parked car, an XC40 with an IHU 3.2: it has the readings, its buttons take taps, and it got its pictures from a USB stick, see [Where the pictures come from](#where-the-pictures-come-from). Nobody has driven with it, so what 2026.12.5 changed about the speed is not seen in a car, and neither are the bars of the last kilometres. 2026.12.2 ran in the same car: it had the weather and the moving road, but the road stood still at first and the speed was late.

![Three screens: a front left tyre that is low, the car parked at dusk with all closed, and the drive in the Comfort look](images/hero.webp)

All pictures here are the real page, drawn on a PC with example values.

The tile shows what is open, a tyre that is low, the range, the lowest tyre pressure and the fuel use. The full screen has more numbers and, behind its round button, a sheet with the raw ones and the state of each source: [What the page shows](#what-the-page-shows). Parked, the upper round button of the tile opens the part of it that the parked session needs, on the tile itself. Changes to the live readings go to a log, which copies itself to a USB stick. The weather comes from the internet, and so do the pictures, once: [The weather](#the-weather), [Where the pictures come from](#where-the-pictures-come-from).
This version is there to answer three questions about one car: which values does its unit give an app, what do the raw numbers mean, and does the app keep running while CarPlay is open?

> [!CAUTION]
> Unofficial software can damage the head unit; you use this at your own risk. Do not use it while driving.

## Install

You need [Homebrew](https://github.com/aaayd/SPAppstore) on the unit, an IHU 3.2, and about 150 MB of free space there. The app takes less than 1 MB. Its pictures are another 42 MB, which it gets by itself once it runs: [Where the pictures come from](#where-the-pictures-come-from). Do this while parked:

1. In Homebrew, open **Repositories**, tap **Add repository** and type `hex/sensus-glance`. **Discover**, on the same tab, lists it too.
2. Install **Glance** from the **Apps** tab.

New versions show up there as updates. With **Update in the background** in Homebrew's settings, which is off at first, the car installs them by itself when it starts. Each one is a download of less than 1 MB, and only pictures that have changed are fetched again.

Without internet in the car, Homebrew also installs from a stick (**Repositories**, **Install from USB**), but takes only a `.vbf` there. Its own `tools/deploy-vbf.py` makes one out of the unzipped package. This way worked in one car, an XC40 with an IHU 3.2. In the same car the download over the internet broke off after three minutes. That was 2026.12.2, with 168 MB. The pictures can come from the same stick, in a folder beside the `.vbf`.
[What changed in each version](CHANGELOG.md).

## The parked session, about 10 minutes

All doors, the tailgate, the windows and the roof are shut. The empty USB stick is for the last step only: with one USB port, the car cannot take the stick and the iPhone together. The app keeps its log on the unit until then. Once the pictures are there, **What to do** in **Diagnostics** shows these steps on the screen, one at a time, and the marks that a step needs in green.

1. Open Glance and tap the lower part of the tile for the full screen, then the round button at its top right for the sheet. Once the pictures are there the sheet has four parts, and what follows is in **Diagnostics**. Leave that open until the **Position** and **Speed** lines no longer say "Asked, nothing yet", which takes a little over a minute at most, see [Left out](#left-out). The app asks for the speed only once a position has come: until then that line says "Not asked yet". Then take a photo: the lines from **Live values** to **Speed** say what the unit gives. If the full screen takes no taps, use the upper round button of the tile instead: it opens the same lines, **All is shut now** and the marks for steps 2 to 5. The speed itself, the four pressures and the line about the run before are only on the full screen.
2. Tap **All is shut now**. The app needs this once, because nobody has written down which number means shut. If it answers "Not kept: the car does not give the doors", the unit gave none, or ten zeros, which the app takes for not filled in: the `[more]` line of the log has them.
3. Open one door, tap **Door**, wait three seconds, shut it. Do the same with each door, then with the windows, the tailgate and the roof (**Other**). Write down which one you opened and what the app calls it: its "Door 1" may be any of your doors. The headline behind the sheet names a corner instead, and takes Door 1 for the front left, 2 for the front right, 3 for the rear left and 4 for the rear right: write down whether that is so.
4. Outdoors, with the engine running and your foot on the brake, stay ten seconds each in P, R, N and D, and tap **Gear** after each change. If the camera covers the app in R, leave that tap out. End in P.
5. Turn the light switch one step at a time and tap **Lights** after each.
6. Close the sheet and tap **Tyres**, which then shows all four. With a low tyre they are there without a tap, and while the car gives no pressures there is no **Tyres**. Compare what is there with the car's own display, corner by corner.
7. Plug the iPhone in and open CarPlay for two minutes, then Glance again. Compare the line about the run before with your photo: the first of the sheet, or the one below the marks in **Diagnostics**. If it has another time now, the unit ended the app meanwhile, in good order or without a word. If nothing has changed, the app kept running or the unit held it, and the log says which. After the car was off, the line always says "without a word": only a change counts.
8. Unplug the iPhone, put the stick in, wait 30 seconds and take it out. `Glance.log` on it is the log of this run, `Glance-before.log` the file before it, see [The log](#the-log). If the unit ended the app in step 7, your marks are in `Glance-before.log`.

## The drive

The driver drives, a passenger does the rest.

1. Open Glance and leave it on the full screen for five minutes. The passenger looks whether the road moves smoothly, then opens **Diagnostics** in the sheet, compares the speed with the car's, reads the **Speed** line, and taps a mark when something happens. While it says "It comes and fits the position", the speed on the page is the car's own, see [The speed](#the-speed).
2. Plug the iPhone in and open CarPlay for at least ten minutes.
3. Park, open Glance again and read the line about the run before, as in step 7 above. Unplug the iPhone, put the stick in, wait 30 seconds and take it out.

## What the page shows

A tap on the lower part of the tile or on its round button opens the full screen. The headline has what matters first: a tyre with less than 2.25 bar, then what is open. With several low tyres the picture shows the lowest. A tap on **Tyres** shows all four pressures. A tap on one of them shows the lowest again, and for three seconds which wheel you tapped.

<img src="images/clip.webp" width="480" alt="A clip: the car is parked, the front left door opens and shuts, then the car drives off and the road moves">

The round button at the top right of the full screen opens the sheet. **Overview** has the numbers in large type, **Appearance** the four looks for the drive, **Diagnostics** the numbers as the car gives them, the state of each source of them, the marks for the log, and **Profile** the car itself. The upper round button of the tile is there until the car drives, which counts from 3 km/h, and again after it has stood for 20 seconds. It opens the lines, the marks and **All is shut now** of **Diagnostics** without the full screen. Until the pictures are there the sheet is one page, with Diagnostics and a button for each look:

| Look | Its large number |
|---|---|
| **Comfort** | the turbo pressure, or the fuel use of the last kilometre while that is not known |
| **Eco** | the fuel use of the last kilometre |
| **Polestar** | the turbo pressure, or the average fuel use while that is not known |
| **Off Road** | the heading |

![The four looks: Comfort, Eco, Polestar and Off Road](images/looks.webp)

Choose the colour of the car in the sheet, under **Appearance**: White, Blue, Graphite or Sage. White is the car of the pictures. The others lie over it and are not Volvo's exact paints.

**Last km** is most likely the fuel use of the last kilometre: on one short drive an XC40 with an IHU 3.2 gave two numbers, about a kilometre apart, and none before them. This version does not have the use of the moment. From the second such number on, Comfort and Eco have a bar for each of the last thirty at the right end of the lower row, the newest at the right. The line is the average, and a bar above it has the colour of the look. The label counts the numbers as kilometres, and two alike in a row count as one, so `Last 30 km` can be a little more. **Average** is an average of the car, but not the one that the driver display shows for the trip.

The app keeps your choice. It does not follow the car's own drive mode, which it does not know. Nothing gives it the turbo pressure or the temperatures of the coolant and the gearbox yet. Two owners of an IHU 3.2 report that the car's gateway closes every connection from the unit, so the app does not ask the engine.

With pictures enabled, open the round button and tap **Profile**. Use the arrows to choose the model, trim and paint. Changing the model clears the trim. Model and trim are saved labels. Paint changes the existing XC40 picture.

On supported units the app asks Sensus at its start for ten configuration codes and reads the tenth character of the vehicle identification number (VIN) for the model year. A dash means no reading. Codes are shown as received, 0 and 255 too. Only a 0 for the driver display counts as no reading: another app found that a unit says so until it knows better. What is missing the app asks for again after a second, four times in all. We have no verified table to turn the codes into model or trim names. The app writes neither the VIN, the year nor the codes to disk or the log. Only the manual choices are saved in `data/profile` and `data/paint`. This has only been tested in the simulator.

The pictures come step by step, so that a unit with little memory keeps a page that works:

1. The page is plain at first. It has the same numbers.
2. The pictures come when all still ones are on the unit's disk, every source has been asked and less than 70 % of the unit's memory is in use.
3. The road moves with the car's speed once the pictures have been on the screen for ten seconds and those of that road are on the disk, again below 70 %.

From 85 % on, the app goes back one step and waits at least a minute before it tries again. When you come back from another app, the pictures are there at once if they had been on the screen for ten seconds, and so is the road if it is still the same one. The app does not check the 70 % again for that.

Which tyre, door and window is at which corner is the order of another Volvo, and nobody has checked it in this car. It is in one place, `order` in `qml/Car.qml`.

### Where the pictures come from

The package has no pictures but the icons of the page. The rest is 34 files, 42 MB together, in a repository of their own: [sensus-glance-pictures](https://github.com/hex/sensus-glance-pictures). The app gets them once and keeps them on the unit's disk. Until the still ones are there, some 11 MB, the page stays plain and says how far they are. If something holds them up, it says `Pictures are missing`, and in a parked car also why.

**From the internet**, by itself, on an IHU 3.2 only. The app fetches one file after the other from `raw.githubusercontent.com`, also while it is hidden behind another app. The still pictures come first, then the road that the page wants, then the one that the next drive needs, then the rest.

**From a USB stick**, on any unit:

1. On the page of [sensus-glance-pictures](https://github.com/hex/sensus-glance-pictures), choose **Code**, **Download ZIP**, and unzip it.
2. Rename the folder to `Glance-pictures` and copy it to the stick, not into another folder.
3. Put the stick in while Glance runs. The app looks for the folder every ten seconds while files are missing, and copies them. It looks between two downloads: a file that is on its way from the internet comes to its end first.

**What goes out:** the name of the file that is asked for, and nothing about you, the car or the app. As with any connection, the request shows the internet address it comes from. But the first road that is asked for is the one of your look, of the hour and of the weather, so GitHub could work these out from the file. When all files are there, the app asks for nothing more.

The app has the SHA-256 of each file built in. A file that is cut short or has other bytes is not kept, from the internet or from a stick. Once a file is on the disk, the app checks its SHA-256 again only when one of its pictures fails, at most once in a run. If the bytes have changed, it deletes the file and fetches it again. The pictures are back once the new file is there, at the latest with the next start of the app after that. If the disk cannot read the file to its end, the file stays and the log has the error. The app does not notice damage that still gives a picture. A file is only fetched while 100 MB beside it stay free. If the unit does not say how much is free, the app takes it for enough.

After a connection that failed, the app waits five minutes, and so it does after three files in a row that the server refused. A refused file is not asked for again until the app starts anew. If the unit's firewall blocks the connection, the app adds the same rule as for [the weather](#the-weather). The **Pictures** line of **Diagnostics** says how many MB are there and what became of the last request, mostly in the words of the table under [The weather](#the-weather).

The road that the next drive needs is the one of the look you chose, of the hour and of the weather. The hour goes by the sun, so the app needs the position for it. Without one it takes day or night as the car says, and that can be the wrong road: a garage is dark by day too. If the car says neither, no road comes first until you drive and the road may move: after ten seconds with the pictures on the screen, and with less than 70 % of the unit's memory in use. Then it is the one for dusk.

The way from a stick worked in one car, an XC40 with an IHU 3.2: all 34 files were there about 20 seconds after the app had started. The rest of this section is simulator only, the way from the internet too.

### The speed

At first the app works out the speed and the heading from the position. An IHU 3.2 also has a function that tells an app the car's own speed and direction, about twice a second. The app takes these once they have fitted the position five times in a row: the speed to an eighth, the direction to 20 degrees. If they then contradict the position five times in a row, by more than a quarter of the speed or by more than 30 degrees, the app goes back to the position until they fit again.

The position is a few seconds behind the car. This is why the app compares the two only at 20 km/h or more, and only when the car's own speed and direction have stayed about the same for six seconds. In city traffic that can take long or never happen.

So the app also compares how far the car went. It adds up the car's own numbers over time, and the speeds by the position. Over a long way the delay no longer counts. Once the position's way is 1500 m, the car's own numbers count if their way is at most a sixteenth shorter or an eighth longer, with 225 m more either way for the delay, and if their direction fitted more than half of the positions. A number in miles gives 62 % of the way and does not count, and neither do knots, metres a second, tenths or hundredths. Once the car's number has been 0 for 4.5 seconds, the time until it is another is left out, unless five positions in a row give 20 km/h or more. Both sums begin again when the numbers or the positions pause for more than three seconds.

While the car's own number is 0, the page shows 0, also before its other numbers count: 0 is 0 in every unit. This holds once the car has given a number other than 0, because a unit that never fills the number in would say 0 for ever. It does not hold while five positions in a row give 20 km/h or more. There is no heading beside such a 0.

The app keeps two facts in `data/told`, each as a yes or a no: that the car has given a number other than 0, and that its numbers fit the position. The next run has both from the car's first number on. When the position contradicts the numbers five times in a row, as above, the file says so too. The way alone does not take back that they fit. Another version of the app begins without them. The file never has the speed, the way or the heading.

When the car's own numbers stop coming, the position takes over after three seconds. If they fitted and the car stood at that moment, it counts as driving again only when the position gives 5 km/h or more, six seconds after the last number at the earliest, because the position comes late and that of a parked car wanders a little. The car's own direction is on the page at any speed, also while the car stands. The position gives a heading only from 5 km/h on. Without any position in a run there is no speed, because nothing could check the car's own. That is so even when an earlier run found that they fit: the app asks for the car's own speed only once a position has come.

## The weather

The app asks [Open-Meteo](https://open-meteo.com/) for the weather where the car is, so that the page can show the sky and the light that are really outside, and the temperature.
**What goes out:** the position in tenths of a degree, which is about ten kilometres, and nothing else about you or the car. No key and no name. As with any connection, the request shows the internet address it comes from.
**When:** only while the app is on the screen, for the first time some ten seconds after its pictures, or as soon as the car has given its position while there are no pictures yet, then every 30 minutes, or 5 minutes after a failure. If you open another app before the request has gone out, it is not sent, and the app asks again when you come back. Only one that goes out just then, or just as the app ends, is still sent. Without a position it does not ask.
**How:** the app first asks the unit to let it reach `api.open-meteo.com`, and gives that back after each request. The connection is encrypted, and the app checks that the server is the right one. If the unit's firewall blocks the lookup of the name or the connection all the same (error 10013), the app adds a rule there, once in a run, and asks again. The rule is for this app only, for HTTPS (TCP 443) and the lookup of names (UDP 53), is called `Glance`, serves the pictures too, and goes when the app ends. If that does not help either, the weather stays unknown. Whether any of this works in a car is not known yet.

The page shows no weather that is more than two hours old. Day, dusk and night on the page go by the sun, and dusk is the half hour before and after sunrise and sunset. Their times come with the weather. While there is none, the app works out the hour by itself, from the position and the time of the satellites. Without a position the page shows day or night as the car says, and dusk when it says neither.

When the car says that it is dark, the car in the picture has its lamps on, by day too, as in a garage or a tunnel. That fits the real lamps only while their switch is on AUTO: nothing tells an app what the lamps do, nor the brake lights or the turn signals.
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

`Glance.log` on the stick is the last run, `Glance-before.log` the file before it. That is the run before, or an earlier part of the last run: after 512 KB the app begins a new file. Each line begins with the seconds since the unit started. The position is never written down, and neither are the speed and the heading, the car's own or those that the app works out. Nor is anything of the VIN, the model year or the codes of the equipment. The `[live]` numbers have the car's own average speed.

| Line | Means |
|---|---|
| `[live] 0:1 4:15 5:1 1 1 1 ...` | the raw numbers have changed. A number before a colon is the place of the first byte after it |
| `[mark] 3 Door at 14:02:31 UTC: ...` | a tap on **Door**, with all raw numbers of that moment |
| `[touch] full screen: touch begins` | the window has got a finger. Then `touch ends`, or `touch taken back` when the touch was ended from outside the page, as for a swipe that the unit keeps for itself. `mouse down` and `mouse up` mean the same for a unit that sends a mouse |
| `[touch] full screen, the page: openSheet pressed` | what on the page has the finger, and `tapped` once the finger has left it on the same control: without that line it was moved away or taken back. `nothing at 300,500`: no control is at this place of the screen. For a finger beside the open tile the log does not say where it was. This line can come twice for one finger |
| `[touch] open tile: no more lines of this kind in this run` | 100 lines are the most in a run, for the open tile and for the full screen by themselves |
| `[motion] It comes and fits the position` | the page has [the car's own speed](#the-speed) from now on: it has fitted the position, in this run or in one before it. `It comes`: it has not fitted yet, or no longer does. `Nothing of use for 3 s`: it has stopped, or gives numbers that no car has. After both the speed is that of the position |
| `[motion] Its way is 101 % of the position's` | how far the car went by its own numbers, as a share of how far it went by the position, once that is 1500 m. Near 100 the numbers are km/h, near 62 miles, near 54 knots, near 28 metres a second. With `: no fit` or `, but its direction is another` the way does not make them count. If they fitted before, they still count, until the position contradicts them as in [The speed](#the-speed). The line comes once in a run, and once more if they fit only later. It has neither way, but it comes when the position's way reaches 1500 m, so the times in the log tell the mean speed until then |
| `[weather] the unit's leave: given, 0` | what the unit said when the app asked it to let the weather through, and its own number for it. After `no word in 2 s` the app tries all the same. `[packs]` has the same line for the pictures, and the next one |
| `[weather] the unit's firewall: open for this app` | the connection was blocked, and the app has added its rule. `refused` or `cannot be asked`: there is none, with the step that failed and the unit's number for it |
| `[weather] state 7, error 0, status 200, 900 ms` | how a request ended: the state from [the table above](#the-weather), the error, the server's status, and how long it took |
| `[scenery] Up to step 1: memory in use 52 % of 1024 MB` | the page has its pictures (step 1), or may move the road (step 2). `waits` and `Back to step`: too much memory is in use |
| `[scenery] The pictures: 10 s on the screen, ...` | they have stood, and their mark is gone. `The moving road` has the same line |
| `[packs] 6 of 34 packs are there` | how many files with [pictures](#where-the-pictures-come-from) the unit's disk had at the start |
| `[packs] All still pictures are there. In this run from the network: 6 packs` | the page can have its pictures. `All pictures are there`: the roads too. When files came from both, the line says `from a stick and the network`. The log never says which files came, how large they were or how long they took: the size tells the road, the road the hour, and that where the car is |
| `[packs] state 3, error 10060, status 0` | a file did not come: the state, the error and the server's status, as for the weather. `A pack on the disk is damaged, and goes` and `A file on the stick is damaged` say what they mean. `A pack on the disk cannot be read: error 23` has the unit's number for the error, and the file stays |
| `[pictures] Decoding takes 750 ms for a million points, reading 40 ms for a megabyte` | how fast the unit makes a picture out of its file |
| `[pictures] No image provider: ...` | the unit's Qt does not take pictures from the app, so there are none |
| `[scenery] The page has comfort: ...` | the page has got a road of the Comfort look. The log does not say for which hour or weather, and has no line when only these change: the time of dusk tells where the car is. In a run in which the page had to wait for a road, the log has no line about the moving road at all |
| `[scenery] 24 frames a second while the road moves: ...` | how smooth the road is, every ten seconds that it moves |
| `[road] data\road is gone, with 24 files` | the app has deleted the roads that version 2026.12.5 or an earlier one had unpacked there |
| `[alive] hidden, 610 s after ...` | the app runs. It writes this every ten seconds, also behind CarPlay |
| `[alive] The app was stopped for 62 s` | the unit held the app and let it go on |
| `[alive] A call of the car has not come back for 30 s: the app ends` | a function of the unit did not answer, the page stood still, and the app ended itself |
| `[before] The run before ended without a word: ...` | the unit ended the app, the app failed, or the car went off. The rest of the line is the last `[alive]` line of that run |
| `[before] The run before ended in good order: ...` | the unit closed the app and told it so. The rest of the line is when that was |

What the numbers are, as read in one IHU 3.0:

| Source | Bytes |
|---|---|
| `live` | 0 day (1) or dark (2), as in one IHU 3.2, 4 brightness of the screen, 15 at most, 5 to 8 tyre states, 12, 16 and 20 units of fuel use, speed and distance (4, 2 and 2: unknown), 24 average fuel use, 28 average speed, 32 fuel use now, 36 range |
| `more` | 0 to 4 doors and tailgate, 5 to 8 windows, 9 roof, 10 and 11 climate, 12 air, 13 not known |
| `settings` | the four tyres, 0.025 bar each, and the fuel use now and on average |

### Left out

Before the app asks a source for the first time in a run, it leaves a mark on the disk, and deletes it when the answer has come. If the app ends while the mark is there, the next runs leave that source out, until you install another version. A function of the unit that has not come back after 30 seconds is such an end: the app ends itself.

The position is asked for once, and the unit then sends it when it has one, so its mark stays until the first one has come. If two runs in a row end before that, the next runs have no position and no speed. One alone may be the car that was switched off. If none has come after 30 seconds, the app stops waiting and the **Position** line says "Asked, nothing in 30 s": there is no position and no speed until the app starts again.

The app asks for **the car's own speed** once a position has come. This source has a mark too, until its first number has come. One run that ends before that is enough: the next runs go by the position alone, until you install another version. If no number has come after 30 seconds, the app stops waiting and the **Speed** line says "Asked, nothing in 30 s".

**The weather** has a mark for the first request of a run, until that request is over. If two runs in a row end meanwhile, the next runs have no weather. The first request for **a file with pictures** has one too, until the server begins to answer: after two such runs the next ones fetch nothing, but still take the files from a stick.

**Qt's way to the pictures** has a mark while the app hands it over at the start. One run that ends there is enough: the next runs have no pictures, until you install another version.

**The pictures** and **the moving road** have a mark each, until they have been on the screen for ten seconds. The time that the page needs to load them does not count. If two runs in a row end before that, the next runs go without them, until you install another version.

What the marks do not catch:

- A later question. If the app ends in one, no mark is there: the next run asks that source again and may end the same way.
- Which source it was. After two ends under the position's mark it is the position that the next runs leave out, whatever ended the app.

## Not known yet

- What each raw number means on an IHU 3.2. One XC40 with a 3.2 gives the live values, the doors and windows, the settings and the position, but most of the meanings come from one car with an IHU 3.0. On a 3.0 the app asks nothing, and says so. It takes a 3.1 for a 3.2.
- Whether the car gives its own speed and direction, also while it stands, and whether they are in km/h and in tenths of a degree. [sensus-apps](https://github.com/Enzo-Amorim/sensus-apps/tree/main/dash) read that in the code of an IHU 3.2. The XC40 gave such numbers while parked, and nobody has driven with them yet. Numbers in miles or in metres a second do not fit the position, at a steady speed or over a way of 1500 m, so the page would keep the position's. One log of a drive that long has the line `[motion] Its way is ... % of the position's`, which settles the unit. Only the simulator has shown the comparison of the ways, the 0 and the kept facts.
- Whether every unit lets the app reach the internet. In that XC40 the weather came without the app's own rule in the firewall, although the unit had not answered the question for its leave within two seconds. Nobody has seen whether the rule helps where the connection is blocked, nor whether the unit lets the app reach `raw.githubusercontent.com`, nor how long 42 MB take in a car.
- Whether the Qt of other units takes pictures from the app. That of the XC40 does. It makes a picture of a million points in about 0.14 seconds, and reads a megabyte from the disk in 0.3 to 0.6. Without that the page stays plain and has all its numbers.
- Which tyre, door and window is which. The range is in kilometres: in that XC40 it was the number on the driver display.
- Whether other units have the memory and the speed for the pictures and the moving road. That XC40 drew 39 to 58 frames a second with 2026.12.2, with less than 40 % of its 2076 MB in use. Nobody has looked whether the unit loads a typeface from a file.
- Whether 0.025 bar is right for this car. The raw number is beside each pressure. 0 and everything over 160 count as unknown, and a tyre with less than 1 bar as low.
- Whether a car can give 0 for every door, window and the roof when all are shut. The app takes ten zeros for values that are not there yet, and shows a dash.

## Building

Linux with clang, lld, llvm, make and uv; ImageMagick for the icons.

    git submodule update --init     once, for the kit
    make test          builds, then runs it in the simulator: every part must say PASS
    make run           by hand in the simulator, which has no car: it prints PROBLEM where the app looks for one
    tests/car_sim.py build/pkg/glance.exe --id 0x9A      by hand, with a car
    make dist          dist/: the package as a zip

The build, the view program and the simulator are [sensus-kit](https://github.com/AYastrebov/sensus-kit), pinned in `kit/`.

## Licences

This app: MIT, Copyright (c) 2026 hex, `LICENSE`. That does not cover the pictures of the car in `pictures/` and `images/`, nor the same pictures in [sensus-glance-pictures](https://github.com/hex/sensus-glance-pictures). Image models made them from pictures in Volvo's own configurator, and the design, the name and the badge they show are Volvo's. This is a hobby project: Volvo has nothing to do with it and has not approved it. Other people's parts: `THIRD-PARTY.md`. `tests/car_sim.py` and the three `*_sim.py` beside it are built on the kit's simulator and are GPL 3.0 only, as that is (`tests/LICENSE-GPL-3.0.txt`); they are not in the package.
