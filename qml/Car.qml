// SPDX-License-Identifier: MIT
// What the program has set in main.qml, in the words and units of the page. Whether a value is known is asked here and nowhere else.
import QtQuick 2.0

QtObject {
    id: car
    objectName: "car"

    // Which of the car's tyres, doors and windows, counted from 0, is at the front left, front right, rear left and rear right.
    // It is the order of one other Volvo (Lysview has it); nobody has checked it in this car. This is the only place to change it.
    property var order: [0, 1, 2, 3]
    property var corners: ["Front left", "Front right", "Rear left", "Rear right"]
    property string dash: "\u2013"

    // ---- the picture ----
    property string mode: ["comfort", "eco", "dynamic", "offroad"].indexOf(root.mode) < 0 ? "comfort" : root.mode
    property string hour: root.hour === "day" || root.hour === "night" ? root.hour : "dusk"
    property string weather: root.weather === "rain" || root.weather === "snow" ? root.weather : "clear"
    property string scene: weather === "clear" ? hour : weather + (hour === "day" ? "day" : "night")
    property string road: mode + "-" + scene    // whose sheets the drive needs
    property bool lamps: root.lamps < 0 ? hour !== "day" : root.lamps > 0

    // ---- standing or driving: a red light is no end of the drive, and an unknown speed changes nothing ----
    property int speed: root.speed
    property bool driving: false
    onSpeedChanged: if (speed >= 3) driving = true
    property Timer stood: Timer { interval: 20000; running: car.driving && car.speed === 0; onTriggered: car.driving = false }

    // ---- tyres, by corner ----
    property var tyres: {
        var bars = [root.tyre1, root.tyre2, root.tyre3, root.tyre4], raws = [root.tyreRaw1, root.tyreRaw2, root.tyreRaw3, root.tyreRaw4], a = [], i, n
        for (i = 0; i < 4; i++) { n = bars[order[i]]; a.push({ known: n >= 0, bar: n / 1000, low: raws[order[i]] >= 0 && n >= 0 && n < 2250 }) }
        return a
    }
    property var low: { var a = [], i; for (i = 0; i < 4; i++) if (tyres[i].low) a.push(i); return a }
    property int lowest: { var m = -1, i; for (i = 0; i < 4; i++) if (tyres[i].known && (m < 0 || tyres[i].bar < tyres[m].bar)) m = i; return m }
    function pressure(corner) { return corner >= 0 && tyres[corner].known ? tyres[corner].bar.toFixed(1) : dash }
    property string others: {                   // the pressures of the tyres that are not low
        var a = [], i
        for (i = 0; i < 4; i++) if (tyres[i].known && !tyres[i].low) a.push(pressure(i))
        a.sort()
        return !a.length ? "" : a[0] === a[a.length - 1] ? "others " + a[0] : "others " + a[0] + dash + a[a.length - 1]
    }

    // ---- what stands open: 0 to 3 the doors by corner, 4 the tailgate, 5 to 8 the windows by corner, 9 the roof ----
    property var open: {
        var a = [], i, at
        for (i = 0; i < 10; i++) { at = i < 4 ? order[i] : i > 4 && i < 9 ? 5 + order[i - 5] : i; if (root.partsState === 2 && root.partsOpen & (1 << at)) a.push(i) }
        return a
    }
    function isOpen(part) { return open.indexOf(part) >= 0 }
    property var openNames: {
        var a = [], doors = [], windows = [], i
        for (i = 0; i < 4; i++) { if (isOpen(i)) doors.push(corners[i] + " door"); if (isOpen(5 + i)) windows.push(corners[i] + " window") }
        if (doors.length) a.push(doors.length === 1 ? doors[0] : doors.length + " doors")
        if (isOpen(4)) a.push("Tailgate")
        if (windows.length) a.push(windows.length === 1 ? windows[0] : windows.length + " windows")
        if (isOpen(9)) a.push("Roof")
        return a
    }
    function listed(from) { var a = [], i; for (i = from; i < openNames.length; i++) a.push(openNames[i].charAt(0).toLowerCase() + openNames[i].slice(1)); return a.join(", ") }

    // ---- the headline. A low tyre comes before anything that is open ----
    property bool wrong: low.length > 0 || open.length > 0
    property bool parked: !driving && speed === 0
    property string air: root.outside === -100 ? "" : signed(root.outside) + " °C outside"
    property string stands: (parked ? "Parked" : "") + (parked && air ? ", " : "") + air
    property string title: low.length === 1 ? corners[low[0]] + " tyre is low" : low.length ? low.length + " tyres are low"
        : open.length ? openNames[0] + " open" : root.partsState === 2 ? "All closed" : root.partsState === 1 ? "Tap All is shut now" : parked ? "Parked" : "Glance"
    property string second: low.length && open.length ? "Open: " + listed(0) : openNames.length > 1 ? "Also open: " + listed(1)
        : driving ? shownSpeed + " km/h, range " + shownRange : wrong || root.partsState === 2 ? stands : root.partsState === 1 ? "Under the round button, once all is shut" : air

    // ---- numbers ----
    property string shownSpeed: speed < 0 ? dash : speed
    property string shownRange: root.range < 0 ? dash : root.range
    function signed(n) { return String(n).replace("-", "\u2212") }
    function tenths(n) { return n < 0 ? dash : (n / 10).toFixed(1) }
    function point(degrees) { return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][Math.round(degrees / 45) % 8] }
    property var table: ({
        coolant: { label: "Coolant", shown: signed(root.coolant), unit: "°C", icon: "coolant", known: root.coolant !== -1000 },
        gearbox: { label: "Gearbox", shown: signed(root.gearbox), unit: "°C", icon: "gearbox", known: root.gearbox !== -1000 },
        outside: { label: "Outside", shown: signed(root.outside), unit: "°C", icon: root.outside < 4 ? "frost" : "outside", known: root.outside !== -100 },
        fuel: { label: "Last km", shown: tenths(root.fuelNow), unit: "l/100", icon: "fuel", known: root.fuelNow >= 0 },
        average: { label: "Average", shown: tenths(root.fuelAverage), unit: "l/100", icon: "average", known: root.fuelAverage >= 0 },
        use: { label: "Fuel use", shown: tenths(root.fuelAverage), unit: "l/100", icon: "fuel", known: root.fuelAverage >= 0 },
        tyres: { label: "Tyres", shown: pressure(lowest), unit: "bar", icon: "tyre", known: lowest >= 0 },
        heading: { label: "Heading", shown: point(root.heading), unit: root.heading + "°", icon: "", known: root.heading >= 0 },
        range: { label: "Range", shown: shownRange, unit: "", icon: "range", known: root.range >= 0 } })     // the car does not say in which unit
    // What each look would like to show beside its one number, the most wanted first. What that number has already is left out.
    property var wishes: ({
        comfort: ["coolant", "gearbox", "outside", "fuel", "average", "tyres", "heading"],
        eco: ["average", "outside", "fuel", "tyres", "heading"],
        dynamic: ["coolant", "gearbox", "fuel", "average", "tyres", "outside"],
        offroad: ["gearbox", "coolant", "tyres", "outside", "heading", "average"] })
    function given(names, most) { var a = [], i; for (i = 0; i < names.length && a.length < most; i++) if (table[names[i]].known && names[i] !== figure.key) a.push(names[i]); return a }
    property bool traced: (mode === "comfort" || mode === "eco") && uses.length > 1      // the bars of the last kilometres have the fourth place
    property var facts: given(wishes[mode], traced ? 3 : 4)
    property var parkedFacts: given(["range", "tyres", "use"], 4)

    // The one number of the look: part is how much of the ring or the band it fills.
    property var turbo: ({ key: "turbo", label: "Turbo", shown: signed((root.turbo / 100).toFixed(1)), unit: "bar", most: "1.5", part: Math.max(0, Math.min(1, root.turbo / 150)), known: root.turbo !== -1000 })
    function fuelRing(key, label, n) { return { key: key, label: label, shown: tenths(n), unit: "l/100", most: "15", part: Math.max(0, Math.min(1, n / 150)), known: n >= 0 } }
    property var figure: mode === "offroad" ? { key: "heading", label: "Heading", shown: root.heading < 0 ? dash : point(root.heading), unit: root.heading < 0 ? "" : root.heading + "°", most: "", part: 0, known: root.heading >= 0 }
        : mode !== "eco" && turbo.known ? turbo : mode === "dynamic" ? fuelRing("average", "Average", root.fuelAverage) : fuelRing("fuel", "Last km", root.fuelNow)

    // The fuel use of the last thirty kilometres. The car gives a new number about once a kilometre and none for the moment. Two alike in a row are one here,
    // also when the number was not known in between.
    property var uses: []
    property int lastUse: root.fuelNow
    onLastUseChanged: if (lastUse >= 0 && lastUse / 10 !== uses[uses.length - 1]) { var a = uses.slice(-29); a.push(lastUse / 10); uses = a }
}
