# Changes

Each version says what it was tried on: a car with its IHU version, or the simulator only.

## 0.1.0-beta, not released

- The first version. Simulator only.
- Shows tyre pressures, range, speed and what is open, and the raw numbers behind them.
- Logs each change of the raw numbers, marks that are tapped, and whether the unit held or ended the app. Never the position.
- **Ask the engine**: a tap makes one network connection inside the car, to its gateway at 198.18.32.1, port 13400, and asks for the absolute manifold pressure once. Only while the car is known to stand still, never by itself. The page and the log have the answer, or why there is none. Nobody has published that the gateway answers a head unit.
- **The weather** where the car is, from Open-Meteo: the position goes out in tenths of a degree, every 30 minutes while the app is on the screen. The app asks the unit to let that one address through, and changes nothing in its firewall. Whether the unit does it has not been tried.
- Asks an IHU 3.2 only. A source is left out from then on if the app ended before its first answer of a run had come. A later call that ends the app is not caught.
- Ends itself when a function of the unit has not come back after 30 s.
