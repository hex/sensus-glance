# Changes

Each version says what it was tried on: a car with its IHU version, or the simulator only.

## Next version

- Simulator only.
- Rain, snow, birds, the moving road, the compass, the ring and the moon no longer depend on arithmetic that the unit's JavaScript engine gets wrong once it runs often. That engine did so in an ARM emulator. Nobody has seen it in a car.
- The speed and the heading come from the car itself when it gives them and they fit the position, about twice a second. Otherwise they come from the position, as before. The car's own heading stays on the page while the car stands. A new line **Speed** in **Diagnostics** and on the tile says which. Nobody has seen these numbers in a car.
- The owner of one XC40 with an IHU 3.2 reports that the speed of 2026.12.2, which comes from the position, is late and is not 0 while the car stands. The next four points are for that. Simulator only.
- The car's own speed also counts once the car has gone 1500 m and the way by its numbers fits the way by the position. A short drive through a city, where no speed stays the same for six seconds, gets it that way.
- While the car's own number is 0, the page shows 0, also before its other numbers count. This holds once the car has given a number other than 0, and not while five positions in a row give 20 km/h or more.
- The app keeps in `data/told` that the car has given a number other than 0, and that its numbers fit, each as a yes or a no. The next run of the same version has both from the car's first number on.
- A new line in the log, `[motion] Its way is 101 % of the position's`, says how the two ways compare after 1500 m. One log of such a drive shows whether the car's numbers are km/h. It has no speed, way or heading, but the times in the log tell the mean speed until then.
- **Last km** instead of **Now** for the fuel use. On a short drive the first car gave two numbers, about a kilometre apart, so it is not the use of the moment. In the Polestar look each bar is such a number.
- The car in the picture has its lamps on when the real car finds it dark, in a garage by day too. The app looked for this in the wrong number before.
- The road of the next drive is unpacked before the car drives, while the app is hidden or the car is parked, so that it moves as soon as the drive begins. In one XC40 with an IHU 3.2 the road of 2026.12.2 stood still for most of the first minute. Simulator only.
- The disk keeps the four roads unpacked last, some 210 MB, and fewer while less than 660 MB are free. Before, every change of the light, the weather or the look unpacked a road again.
- A car that is switched off while a road is unpacked counts against the moving road only when two runs in a row end so and the second has unpacked no picture.
- The `[road]` line of the log says how long reading, unpacking, writing and waiting for the disk took. The log has only the look of a road now, not its hour or weather: the time of dusk tells where the car is.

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
