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

    Rectangle {
        x: root.placeX; y: root.placeY - root.banner
        width: root.placeWidth; height: root.banner
        visible: root.banner > 0
        color: "#181818"
        Image { id: logo; x: 28; anchors.bottom: parent.bottom; anchors.bottomMargin: 14; source: "logo.png" }
        Text {
            anchors.left: logo.right; anchors.leftMargin: 20; anchors.verticalCenter: logo.verticalCenter
            text: "Car Data"; color: "#ffffff"; font.pixelSize: 44
        }
    }

    Rectangle {
        x: root.placeX; y: root.placeY
        width: root.placeWidth; height: root.placeHeight
        color: "#181818"
        clip: true

        // the tile: 748 x 397
        Item {
            anchors.fill: parent
            visible: !root.full

            Row {
                x: 20; y: 12
                Value { objectName: "tileTyre1"; width: 177; name: "Tyre 1, bar"; pixels: 64; value: root.bar(root.tyre1) }
                Value { objectName: "tileTyre2"; width: 177; name: "Tyre 2, bar"; pixels: 64; value: root.bar(root.tyre2) }
                Value { objectName: "tileTyre3"; width: 177; name: "Tyre 3, bar"; pixels: 64; value: root.bar(root.tyre3) }
                Value { objectName: "tileTyre4"; width: 177; name: "Tyre 4, bar"; pixels: 64; value: root.bar(root.tyre4) }
            }
            Value { objectName: "tileRange"; x: 20; y: 136; width: 177; name: "Range"; pixels: 64; value: root.number(root.range) }
            Value {
                objectName: "tileOpen"
                x: 197; y: 136; width: 531
                name: "Open"; pixels: 38; lines: 2
                value: root.openParts(root.partsState, root.partsOpen, "First tap All is shut now, on the full screen")
            }
            Button {
                objectName: "fullScreen"
                x: 428; y: 281
                width: 300; height: 96
                label: "Full screen"
                onTapped: root.wantsFullScreen()
            }
        }

        // the full screen: 748 x 856
        Item {
            anchors.fill: parent
            visible: root.full

            Line { objectName: "fullBefore"; x: 20; y: 4; width: 708; value: root.beforeSays }
            Grid {
                x: 20; y: 71
                columns: 2; columnSpacing: 20
                Text { text: "Live values"; color: "#b8b8b8"; font.pixelSize: 24 }
                Line { objectName: "fullLive"; width: 500; maximumLineCount: 1; value: root.liveSays }
                Text { text: "Doors, windows"; color: "#b8b8b8"; font.pixelSize: 24 }
                Line { objectName: "fullMore"; width: 500; maximumLineCount: 1; value: root.moreSays }
                Text { text: "Tyres, fuel"; color: "#b8b8b8"; font.pixelSize: 24 }
                Line { objectName: "fullSettings"; width: 500; maximumLineCount: 1; value: root.settingsSays }
                Text { text: "Position"; color: "#b8b8b8"; font.pixelSize: 24 }
                Line { objectName: "fullPosition"; width: 500; maximumLineCount: 1; value: root.positionSays }
                Text { text: "Engine"; color: "#b8b8b8"; font.pixelSize: 24 }
                Line { objectName: "fullGateway"; width: 500; maximumLineCount: 1; value: root.gatewaySays }
            }
            Row {
                x: 20; y: 237
                Value { objectName: "fullTyre1"; width: 125; name: "Tyre 1, bar"; value: root.bar(root.tyre1) }
                Value { objectName: "fullRaw1"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw1) }
                Value { objectName: "fullTyre2"; width: 125; name: "Tyre 2, bar"; value: root.bar(root.tyre2) }
                Value { objectName: "fullRaw2"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw2) }
                Value { objectName: "fullTyre3"; width: 125; name: "Tyre 3, bar"; value: root.bar(root.tyre3) }
                Value { objectName: "fullRaw3"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw3) }
                Value { objectName: "fullTyre4"; width: 125; name: "Tyre 4, bar"; value: root.bar(root.tyre4) }
                Value { objectName: "fullRaw4"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw4) }
            }
            Value { objectName: "fullRange"; x: 20; y: 330; width: 120; name: "Range"; value: root.number(root.range) }
            Value { objectName: "fullSpeed"; x: 140; y: 330; width: 160; name: "Speed, km/h"; value: root.number(root.speed) }
            Value {
                objectName: "fullOpen"
                x: 300; y: 330; width: 428
                name: "Open"; pixels: 24; lines: 2
                value: root.openParts(root.partsState, root.partsOpen, "First tap All is shut now, when all is shut")
            }
            Column {
                x: 20; y: 424
                Line { objectName: "fullLiveRaw"; width: 708; value: root.liveRaw }
                Line { objectName: "fullMoreRaw"; width: 708; value: root.moreRaw }
            }
            Button {
                objectName: "allShut"
                x: 20; y: 556
                width: 230; height: 90
                label: "All is shut now"
                base: "#1f7f48"
                onTapped: root.allShut()
            }
            Line { objectName: "fullShut"; x: 266; y: 556; width: 462; maximumLineCount: 1; value: root.shutSays }
            Line { objectName: "fullMark"; x: 266; y: 606; width: 462; maximumLineCount: 1; font.pixelSize: 28; value: root.markSays }
            Grid {
                x: 20; y: 654
                columns: 4; spacing: 8
                Button { objectName: "markDoor"; width: 171; height: 90; label: "Door"; onTapped: root.marked(label) }
                Button { objectName: "markWindow"; width: 171; height: 90; label: "Window"; onTapped: root.marked(label) }
                Button { objectName: "markTailgate"; width: 171; height: 90; label: "Tailgate"; onTapped: root.marked(label) }
                Button { objectName: "markGear"; width: 171; height: 90; label: "Gear"; onTapped: root.marked(label) }
                Button { objectName: "markLights"; width: 171; height: 90; label: "Lights"; onTapped: root.marked(label) }
                Button { objectName: "markOther"; width: 171; height: 90; label: "Other"; onTapped: root.marked(label) }
            }
            Button {
                objectName: "askGateway"
                x: 378; y: 752                      // beside the last two marks
                width: 350; height: 90
                label: "Ask the engine"
                base: "#1f487f"
                onTapped: root.askGateway()
            }
        }
    }
}
