// SPDX-License-Identifier: MIT
// Car Data. The unit has Qt 5.1: QtQuick 2.0 and ES5 JavaScript only, no QtQuick.Controls.
// The window covers the whole screen and is see-through; the kit's host/tile.cpp says which part of it is ours.
import QtQuick 2.0

Item {
    id: root
    width: 768
    height: 1024

    // set by the host
    property int placeX: 0
    property int placeY: 0
    property int placeWidth: 0
    property int placeHeight: 0
    property int banner: 0                  // the height above the place where the unit takes the touches: room for a title
    property int full: 0
    signal wantsFullScreen()

    // to the program: host/page.def
    signal marked(string what)              // something is being opened, moved or switched at this moment
    signal allShut()                        // all doors and windows are shut now
    signal askGateway()                     // ask the engine once, through the car's gateway
    signal wantsLook(string mode)           // one of the four words of mode
    signal wantsRoad(string name)           // its sheets, such as "comfort-day"; "" when no road is needed
    signal stands(int much)                 // of the scenery, on the screen: 0 nothing, 1 the pictures, 2 the moving road too

    // from the program: host/app.c. A number of -1 is not known
    property int tyre1: -1                  // thousandths of a bar
    property int tyre2: -1
    property int tyre3: -1
    property int tyre4: -1
    property int tyreRaw1: -1               // the car's own number for it
    property int tyreRaw2: -1
    property int tyreRaw3: -1
    property int tyreRaw4: -1
    property int range: -1                  // in the car's unit, whichever that is
    property int speed: -1                  // km/h
    property int fuelNow: -1                // tenths of a litre for 100 km
    property int fuelAverage: -1
    property int heading: -1                // degrees, 0 is north
    property int outside: -100              // degrees Celsius; -100 is not known
    property int turbo: -1000               // hundredths of a bar above the air outside; -1000 is not known, as for the next two
    property int coolant: -1000             // degrees Celsius
    property int gearbox: -1000
    property int lamps: -1                  // 1: the headlamps are on
    property string mode: "comfort"         // comfort, eco, dynamic, offroad: the look
    property string hour                    // day, dusk, night
    property string weather                 // clear, rain, snow
    property int moonHeight: -1000          // degrees above the horizon; -1000: nobody knows where it stands, as for the next three
    property int moonDirection: -1000       // degrees, 0 is north
    property int moonPhase: -1000           // degrees: 0 new, 180 full
    property int moonTilt: -1000            // degrees that its north leans to the left
    property int scenery: 0                 // 0: no pictures; 1: still ones; 2: the moving road too
    property string roadFiles               // where the sheets of wantsRoad's road are unpacked, ending in its name; "" until they are
    property int partsState: 0              // 0: the car does not give them; 1: it is not known yet how they look when shut; 2: partsOpen is right
    property int partsOpen: 0               // a bit for each of partNames, the first is 1
    property string liveSays                // the state of each source, in words
    property string moreSays
    property string settingsSays
    property string positionSays
    property string gatewaySays             // the engine's answer, or why there is none
    property string weatherSays             // what became of the last question for the weather
    property string liveRaw                 // their raw numbers, each group after the place of its first byte
    property string moreRaw
    property string beforeSays              // how the run before ended
    property string markSays                // the last mark
    property string shutSays                // what became of the last allShut

    property var partNames: ["Door 1", "Door 2", "Door 3", "Door 4", "Tailgate", "Window 1", "Window 2", "Window 3", "Window 4", "Roof"]

    function number(n) { return n < 0 ? "\u2013" : "" + n }
    function bar(n) { return n < 0 ? "\u2013" : (Math.round(n / 10) / 100).toFixed(2) }
    function openParts(state, open, needsShut) {
        if (state === 0) return "\u2013"
        if (state === 1) return needsShut
        var names = []
        for (var i = 0; i < partNames.length; i++) if (open & (1 << i)) names.push(partNames[i])
        return names.length ? names.join(", ") : "All shut"
    }


    // ---- the page ----

    property string road: scenery > 1 && placeWidth > 0 && car.driving ? car.mode + "-" + car.scene : ""
    onRoadChanged: wantsRoad(road)
    property int much: stage.up > 0.5 ? stage.rolls ? 2 : 1 : 0
    onMuchChanged: stands(much)

    Car { id: car }
    Look { id: look }

    Item {
        id: page
        x: root.placeX; y: root.placeY - root.banner
        width: root.placeWidth; height: root.placeHeight + root.banner       // the tile: 748 x 576, of which the unit takes the touches down to 179; the full screen: 748 x 856
        clip: true
        property bool race: car.driving && car.mode === "dynamic"
        property bool calm: car.driving && !car.wrong                       // nothing to say: the numbers have the top

        Rectangle { anchors.fill: parent; color: look.ground }
        Stage { id: stage; anchors.fill: parent }

        // the light or the shadow behind the headline
        Rectangle {
            id: shade
            width: 748; height: root.full ? 190 : 150
            opacity: !stage.sound || page.race && !page.calm || stage.kind === "above" && !look.light ? 0 : stage.up
            property var tones: look.light ? root.full ? ["#59DDEBF7", "#28DDEBF7", "#00DDEBF7"] : ["#2EDDEBF7", "#12DDEBF7", "#00DDEBF7"]
                : stage.scene === "rainday" ? ["#B3182028", "#50182028", "#00101820"] : look.bright ? ["#A6121E2C", "#6E121E2C", "#00101820"] : ["#73040A14", "#33040A14", "#00101820"]
            gradient: Gradient { GradientStop { position: 0; color: shade.tones[0] } GradientStop { position: 0.55; color: shade.tones[1] } GradientStop { position: 1; color: shade.tones[2] } }
        }

        Top { visible: page.calm }
        Say {
            objectName: "title"
            visible: !page.calm
            x: 38; y: root.full ? 28 : 20; width: root.full ? 570 : 480
            size: 46; strong: true; color: car.wrong ? look.warn : look.ink
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 32
            text: car.title
        }
        Say {
            objectName: "second"
            visible: !page.calm
            x: 39; y: root.full ? 86 : 74; width: 560
            size: 27; color: car.wrong && car.second !== car.stands ? look.ink : look.soft
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 24
            text: car.second
        }

        Dash { shown: page.race }

        // the tile
        Item {
            anchors.fill: parent
            visible: !root.full
            Row {
                x: 38; y: 474; spacing: 14
                visible: !car.driving
                Repeater { model: car.parkedFacts; Fact {
                    width: 176; key: modelData
                    wrong: key === "tyres" && car.low.length > 0
                    label: wrong ? car.corners[car.lowest] : car.table[key].label
                    visible: !(wrong && car.low.length === 1 && page.pointed)
                } }
            }
            Repeater { model: car.facts.slice(0, 1); Fact { visible: car.driving; x: 30; y: page.race ? 482 : 474; key: modelData } }
            Figure { visible: car.driving; y: 474; size: 58 }
            MouseArea { y: 179; width: 748; height: 397; onClicked: root.wantsFullScreen() }
            Knob { objectName: "fullScreen"; x: 632; y: page.race ? 478 : 466; icon: "more"; pale: false; onTapped: root.wantsFullScreen() }
        }
        property bool pointed: stage.kind === "low" && stage.lit            // the picture itself has the pressure of the low tyre

        // the full screen
        Item {
            anchors.fill: parent
            visible: root.full
            Knob { objectName: "openSheet"; x: 632; y: 24; icon: "mark"; onTapped: sheet.shown = true }
            Item {
                id: standing
                property bool apart: false                                  // the four pressures instead of the lowest
                property bool corners: car.lowest >= 0 && (apart || car.low.length > 0)
                anchors.fill: parent
                opacity: car.driving ? 0 : 1; visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: 400 } }
                Row {
                    x: 38; y: 748; spacing: 11
                    Repeater { model: standing.corners ? [] : car.parkedFacts; Fact { key: modelData; onTapped: if (key === "tyres") standing.apart = true } }
                    Repeater { model: standing.corners ? 4 : 0; Fact {
                        label: car.corners[index]; shown: car.pressure(index); unit: "bar"; wrong: car.tyres[index].low
                        visible: !(wrong && car.low.length === 1 && page.pointed)
                        onTapped: standing.apart = false
                    } }
                }
            }
            Item {
                anchors.fill: parent
                opacity: car.driving && !page.race ? 1 : 0; visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: 400 } }
                // the ends of the ring
                Say { visible: page.ringed; x: 66 - width; y: 622; size: 24; color: look.lowSoft; text: "0" }
                Say { visible: page.ringed; x: 682; y: 622; size: 24; color: look.lowSoft; text: car.figure.most }
                Figure { y: 650 }
                Row { x: 38; y: 760; spacing: 11; Repeater { model: car.facts; Fact { key: modelData } } }
            }
            Sheet { id: sheet }
        }
        property bool ringed: stage.kind === "road" && stage.lit && car.figure.known && car.figure.most !== ""
    }
}
