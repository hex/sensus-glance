# Changes

Each version says what it was tried on: a car with its IHU version, or the simulator only.

## 2027.1.1

- Comfort and Eco show the fuel use of the last thirty kilometres as bars, at the right end of the lower row. Polestar had them already. They come with the second number of the car, and the row then has three numbers beside them instead of four.
- A fuel use that is gone for a moment and comes back the same no longer counts as another kilometre, and while the average is not known no bar is marked as above it. Both hold for Polestar too.
- The line under the headline of the tile can be read at dusk, in rain and with a low tyre. The same goes for the two ends of the ring above snow.
- **What to do**, in Diagnostics, leads through the parked session on the screen: eight steps, one at a time, with the marks that a step needs in green. It is there once the pictures are.
- The parked session and the drive need the USB stick only at the end, once you have unplugged the iPhone. Some cars have one USB port for both.
- A test build with most of this ran in one parked car, an XC40 with an IHU 3.2. The buttons of the full screen take taps there, **What to do** opens, and all 34 files with pictures came from the stick in about 20 seconds. Not confirmed in a car yet: the bars, which need a drive, the stick at the end, and the line under the headline.

## 2026.12.6

- The buttons take taps in the car. In 2026.12.5 and before it the buttons of the full screen took none, and a tap on a round button of the tile counted as a tap on the tile. The first log with touches, from an XC40 with an IHU 3.2, has `openSheet pressed` and then `nothing at` for each tap. The light that shows a press was an item inside the touch area, and the unit's Qt loses such a touch. Now the light lies beside the area. On a PC, Qt 5.1.1 with a setting that treats touches as the unit seems to lost the taps in the same way, and takes them now. No car has run this yet.
- The package is less than 1 MB instead of 168 MB. An install from a stick took six minutes in the first car, nearly all of it for the pictures.
- The pictures come once, after the install: from the new repository [sensus-glance-pictures](https://github.com/hex/sensus-glance-pictures) over the internet, or from the folder `Glance-pictures` on a USB stick. They are 42 MB, and an update of the app fetches only those that have changed. Until the still ones are there the page is plain and says how far they are.
- A second address on the internet for that, `raw.githubusercontent.com`, on an IHU 3.2 only. The request says nothing about the car, but the first road that is asked for tells GitHub the hour and the weather.
- The app reads the pictures itself, as WebP, and hands them to Qt. It no longer unpacks a road on the disk, and at the first start it deletes the roads that an earlier version had unpacked, up to 210 MB.
- A new line **Pictures** in **Diagnostics**, and `[packs]` and `[pictures]` lines in the log.
- When you open another app before a request for the weather has gone out, it is not sent, unless it goes out just then. 2026.12.5 could still send it some seconds after its page was hidden.
- The app adds its rule to the unit's firewall only when the lookup of a name or a connection was refused with error 10013. In 2026.12.5 that error did it at any step of a request.
- All of this is simulator only.

## 2026.12.5

- Simulator only. The last version that ran in a car is 2026.12.2, in an XC40 with an IHU 3.2. Most of this version is about what its owner saw there.
- The moving road moves from the start of the drive. With 2026.12.2 it stood still for most of the first minute, because the app unpacked its pictures only then. Now the app does that before the drive, while it is hidden or the car is parked.
- The disk keeps the four roads unpacked last, some 210 MB, and fewer while less than 660 MB are free. Before, every change of the light, the weather or the look unpacked a road again.
- The speed and the heading come from the car itself, about twice a second, once its numbers fit the position. The position alone is late, and the owner reports a speed while the car stood. Nobody has seen the car's own numbers yet.
- The car's numbers count after five positions in a row that fit at a steady speed, or after 1500 m when both ways are about as long. A short drive through a city is enough for that.
- While the car's own number is 0, the page shows 0, also before its other numbers count. The car has to give a number other than 0 first, and five positions in a row at 20 km/h or more overrule the 0. The car's own heading stays on the page while the car stands.
- The app keeps in `data/told` that the car has given a number other than 0, and that its numbers fit, each as a yes or a no. The next run of the same version starts with both.
- A new line **Speed** in **Diagnostics** and on the tile says where the speed comes from. A new line in the log, `[motion] Its way is 101 % of the position's`, says after 1500 m how the two ways compare, so one log of such a drive shows whether the car's numbers are km/h. It has no speed, way or heading, but the times in the log tell the mean speed until then.
- **Last km** instead of **Now** for the fuel use. On a short drive the first car gave two numbers, about a kilometre apart, so it is not the use of the moment. In the Polestar look each bar is such a number.
- The car in the picture has its lamps on when the real car finds it dark, in a garage by day too. The app looked for this in the wrong number before.
- Rain, snow, birds, the moving road, the compass, the ring and the moon no longer depend on arithmetic that the unit's JavaScript engine gets wrong once it runs often. That was seen in an ARM emulator, not in a car.
- Unpacking a road has its own mark. When two runs in a row end while the app unpacks one, the next runs go without the moving road. A car that is switched off meanwhile does not count when the second run has unpacked at least one picture.
- The `[road]` line of the log says how long reading, unpacking, writing and waiting for the disk took. The log has only the look of a road now, not its hour or weather, because the time of dusk tells where the car is.

## 2026.12.4

- Simulator only.
- **Ask the engine** is gone. Two owners of an IHU 3.2 report that the car's gateway closes every connection from the unit.

## 2026.12.3

- Simulator only.
- The log says which touches reach the app and what on the page takes them, for the open tile and for the full screen. In the first car that ran the app, an XC40 with an IHU 3.2, the full screen of 2026.12.2 took no taps, and its log has no lines for touches.
- A second round button on the tile, until the car drives: it opens **All is shut now**, **Ask the engine**, the marks and the states of **Diagnostics** on the tile itself, without the full screen.
- **Profile**, a fourth part of the sheet: model, trim and colour, chosen by hand, the model year, and the car's own codes for its equipment, as numbers. For the year the app reads the tenth character of the VIN, and nothing of the VIN is in the log or in a file.

## 2026.12.2

- It ran in one car, an XC40 with an IHU 3.2: the tile took taps, the full screen took none.
- The car has four colours to choose from under **Appearance**: White, Blue, Graphite and Sage. They are not Volvo's exact paints, and from above the open doors and some edges stay white for now.
- The gauge in Comfort and Eco glows less.
- On a dry road each rear tyre has a dark spot under it, so the car sits on the road better.

## 2026.12.1

- The first version. Simulator only.
- Shows tyre pressures, range, speed and what is open, and the raw numbers behind them.
- Logs each change of the raw numbers, marks that are tapped, and whether the unit held or ended the app. Never the position.
- **Ask the engine**: a tap makes one network connection inside the car, to its gateway at 198.18.32.1, port 13400, and asks for the absolute manifold pressure once. Only while the car is known to stand still, never by itself. The page and the log have the answer, or why there is none. Nobody has published that the gateway answers a head unit.
- **The weather** where the car is, from Open-Meteo: the position goes out in tenths of a degree, every 30 minutes while the app is on the screen. The app asks the unit to let that one address through. Only if the unit blocks the connection all the same, the app adds a rule to its firewall: for this app, TCP 443 and UDP 53, gone when the app ends. Nobody has tried it in a car.
- **The look**: pictures of the car parked, from above with what is open, and at a low tyre, and four looks for the drive with a road that moves at the car's speed. The sky goes by the weather, the light by the sun, and the moon stands where it really is. The pictures come step by step while the unit has the memory for them, and go again when it has not.
- A tyre with less than 1 bar counts as low, not as unknown.
- Asks an IHU 3.2 only, and takes a 3.1 for one. A source is left out from then on if the app ended before its first answer of a run had come; the position, the weather, the pictures and the moving road only after two such runs in a row, as one may be the car that was switched off. A later call that ends the app is not caught.
- Ends itself when a function of the unit has not come back after 30 s.
