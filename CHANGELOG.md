# Changes

Each version says what it was tried on: a car with its IHU version, or the simulator only.

## 0.1.0-beta, not released

- The first version. Simulator only.
- Shows tyre pressures, range, speed and what is open, and the raw numbers behind them.
- Logs each change of the raw numbers, marks that are tapped, and whether the unit held or ended the app. Never the position.
- Asks an IHU 3.2 only. A source is left out from then on if the app ended before its first answer of a run had come. A later call that ends the app is not caught.
- Ends itself when a function of the unit has not come back after 30 s.
