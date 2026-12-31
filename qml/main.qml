// SPDX-License-Identifier: MIT
// Glance. The unit has Qt 5.1: QtQuick 2.0 and ES5 JavaScript only, no QtQuick.Controls.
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
    signal wantsLook(string mode)           // one of the four words of mode
    signal wantsPaint(int choice)           // the place of a colour in finishes
    signal wantsProfile(int model, int trim)        // their places in the lists of Profile.qml
    signal wantsRoad(string name)           // its sheets, such as "comfort-day"; "" when no road is needed
    signal roadAhead(string name)           // the road that the next drive needs, so that its sheets are fetched before others; "" while the hour is not known
    signal stands(int much)                 // of the scenery, on the screen: 0 nothing, 1 the pictures, 2 the moving road too
    signal felt(string what)                // what has the finger, for the log: every area that takes one says so, or the touch seems lost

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
    property int fuelNow: -1                // tenths of a litre for 100 km, in the last kilometre: the car's own "now"
    property int fuelAverage: -1
    property int heading: -1                // degrees, 0 is north
    property int outside: -100              // degrees Celsius; -100 is not known
    property int turbo: -1000               // hundredths of a bar above the air outside; -1000 is not known, as for the next two
    property int coolant: -1000             // degrees Celsius
    property int gearbox: -1000
    property int lamps: -1                  // 1: the headlamps are on
    property string mode: "comfort"         // comfort, eco, dynamic, offroad: the look
    property int paintIndex: 0              // the car's colour, a place in finishes; 0: the pictures as they are
    property int paintSaved: 1              // 0: the disk did not take the choice
    property int modelIndex: 0              // chosen by hand, a place in the lists of Profile.qml; 0: not chosen
    property int trimIndex: 0
    property int profileSaved: 1            // 0: the disk did not take the choice
    property int modelYear: -1              // by the tenth character of the VIN
    property int vehicleType: -1            // the car's own codes, as for the next nine: nobody has published what they mean
    property int engineCode: -1
    property int propulsionCode: -1
    property int gearboxCode: -1
    property int unitCode: -1
    property int audioCode: -1
    property int steeringCode: -1
    property int instrumentCode: -1
    property int hudCode: -1
    property int telematicsCode: -1
    property string hour                    // day, dusk, night
    property string weather                 // clear, rain, snow
    property int moonHeight: -1000          // degrees above the horizon; -1000: nobody knows where it stands, as for the next three
    property int moonDirection: -1000       // degrees, 0 is north
    property int moonPhase: -1000           // degrees: 0 new, 180 full
    property int moonTilt: -1000            // degrees that its north leans to the left
    property int scenery: 0                 // 0: no pictures; 1: still ones; 2: the moving road too
    property int pictureFaults: 0           // how many pictures of image://glance/ the program could not give in this run: a clear point is in the place of each
    property int picturesTaken: 1           // 0: this unit's Qt does not take the program's pictures
    property int picturesHave: 0            // kilobytes of the pictures that the program has fetched so far
    property int picturesAll: 0             // and of all of them
    property int stillsHave: 0              // the same of the still pictures alone: the page gets none before all of these are there
    property int stillsAll: 0
    property string roadThere               // the road whose sheets the page may have, wantsRoad's; "" for none
    property int partsState: 0              // 0: the car does not give them; 1: it is not known yet how they look when shut; 2: partsOpen is right
    property int partsOpen: 0               // a bit for each of partNames, the first is 1
    property string liveSays                // the state of each source, in words
    property string moreSays
    property string settingsSays
    property string positionSays
    property string motionSays              // of the car's own speed and direction
    property string weatherSays             // what became of the last question for the weather
    property string profileSays
    property string packsSays               // what became of the last request for pictures, or why there is none
    property string liveRaw                 // their raw numbers, each group after the place of its first byte
    property string moreRaw
    property string beforeSays              // how the run before ended
    property string markSays                // the last mark
    property string shutSays                // what became of the last allShut

    property var partNames: ["Door 1", "Door 2", "Door 3", "Door 4", "Tailgate", "Window 1", "Window 2", "Window 3", "Window 4", "Roof"]
    // The colours of the car. data\paint keeps the place in the list: add at the end only, and raise PAINT_COUNT in host/app.c.
    property var finishes: ["White", "Blue", "Graphite", "Sage"]
    property var paints: ["#e6e9ed", "#06457b", "#202933", "#477467"]

    function number(n) { return n < 0 ? "\u2013" : "" + n }
    function megabytes(have, all) { return Math.round(have / 1000) + " of " + Math.round(all / 1000) + " MB" }
    function bar(n) { return n < 0 ? "\u2013" : (Math.round(n / 10) / 100).toFixed(2) }
    function openParts(state, open, needsShut) {
        if (state === 0) return "\u2013"
        if (state === 1) return needsShut
        var names = []
        for (var i = 0; i < partNames.length; i++) if (open & (1 << i)) names.push(partNames[i])
        return names.length ? names.join(", ") : "All shut"
    }


    // ---- the page ----

    property string road: scenery > 1 && placeWidth > 0 && car.driving ? car.road : ""
    onRoadChanged: wantsRoad(road)
    property string ahead: hour === "" ? "" : car.road
    onAheadChanged: roadAhead(ahead)
    property int much: stage.up > 0.5 ? stage.rolls ? 2 : 1 : 0
    onMuchChanged: stands(much)

    // Stable keys keep a value update from rebuilding the whole row.
    property string parkedKeys: car.parkedFacts.join(",")
    property string driveKeys: car.facts.join(",")
    Car { id: car }
    Look { id: look }

    // Below everything: only a finger that nothing else takes comes here, and it is not taken here either.
    // Beside the tile are other apps, and others can read the log: it does not say where a finger was there
    MouseArea { id: rest; anchors.fill: parent
        function ours(x, y) { return root.full || x >= root.placeX && x < root.placeX + root.placeWidth && y >= root.placeY - root.banner && y < root.placeY + root.placeHeight }
        onPressed: { root.felt(rest.ours(mouse.x, mouse.y) ? "nothing at " + Math.round(mouse.x) + "," + Math.round(mouse.y) : "nothing, outside the tile"); mouse.accepted = false } }

    Item {
        id: page
        x: root.placeX; y: root.placeY - root.banner
        width: root.placeWidth; height: root.placeHeight + root.banner       // the tile: 748 x 576, of which the unit takes the touches down to 179; the full screen: 748 x 856
        clip: true
        property bool race: car.driving && car.mode === "dynamic"
        property bool calm: car.driving && !car.wrong                       // nothing to say: the numbers have the top

        Rectangle { anchors.fill: parent; color: look.ground }
        property real enter: car.wrong || car.driving ? 1 : Math.max(0, Math.min(1, (stage.welcome - 0.52) / 0.48))
        property real expand: 0
        property bool large: root.full > 0
        onLargeChanged: {
            if (large && car.parked && !car.wrong && stage.lit) expandView.restart()
            else { expandView.stop(); expand = 0 }
        }
        NumberAnimation { id: expandView; target: page; property: "expand"; from: 1; to: 0; duration: 290; easing.type: Easing.OutCubic }
        Stage { id: stage; anchors.fill: parent }
        Missing { y: (root.full ? 400 : 240) - height / 2 }
        // the light or the shadow behind the headline
        Rectangle {
            id: shade
            width: 748; height: 190
            opacity: !stage.sound || page.race && !page.calm || stage.kind === "above" && !look.light ? 0 : stage.up
            property var tones: look.light ? root.full ? ["#59DDEBF7", "#28DDEBF7", "#00DDEBF7"] : ["#2EDDEBF7", "#12DDEBF7", "#00DDEBF7"]
                : stage.scene === "rainday" ? ["#B3182028", root.full ? "#66182028" : "#99182028", "#00101820"] : look.bright ? ["#A6121E2C", "#6E121E2C", "#00101820"] : root.full ? ["#73040A14", "#33040A14", "#00101820"] : ["#80040A14", "#73040A14", "#00040A14"]
            gradient: Gradient { GradientStop { position: 0; color: shade.tones[0] } GradientStop { position: 0.55; color: shade.tones[1] } GradientStop { position: 1; color: shade.tones[2] } }
        }

        Top { visible: page.calm }
        Say {
            objectName: "title"
            visible: !page.calm
            opacity: 0.6 + 0.4 * page.enter
            transform: Translate { y: 7 * (1 - page.enter) + 8 * page.expand }
            x: 38; y: root.full ? 28 : 20; width: root.full ? 570 : 480
            size: 46; strong: true; color: car.wrong ? look.warn : look.ink
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 32
            text: car.title
        }
        Say {
            objectName: "second"
            visible: !page.calm
            opacity: 0.6 + 0.4 * page.enter
            transform: Translate { y: 7 * (1 - page.enter) + 8 * page.expand }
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
                opacity: 0.55 + 0.45 * page.enter
                Repeater { model: root.parkedKeys ? root.parkedKeys.split(",") : []; Fact {
                    width: 176; key: modelData
                    wrong: key === "tyres" && car.low.length > 0
                    label: wrong ? car.corners[car.lowest] : car.table[key].label
                    visible: !(wrong && car.low.length === 1 && page.pointed)
                } }
            }
            Repeater { model: root.driveKeys ? [root.driveKeys.split(",")[0]] : []; Fact { visible: car.driving; x: 30; y: page.race ? 482 : 474; key: modelData } }
            Figure { visible: car.driving; y: 474; size: 58 }
            MouseArea { id: tileTap; y: 179; width: 748; height: 397; onPressed: root.felt("tile pressed"); onClicked: { root.felt("tile tapped"); root.wantsFullScreen() } }
            Rectangle { anchors.fill: tileTap; color: "white"; opacity: tileTap.pressed && tileTap.containsMouse ? 0.07 : 0
                Behavior on opacity { NumberAnimation { duration: tileTap.pressed ? 70 : 160 } } }
            Knob { objectName: "fullScreen"; x: 632; y: page.race ? 478 : 466; icon: "more"; pale: false; onTapped: root.wantsFullScreen() }
            Knob { objectName: "openTileSheet"; visible: !car.driving; x: 632; y: 360; icon: "mark"; pale: false; onTapped: tileSheet.shown = true }
            TileSheet { id: tileSheet; property bool driving: car.driving; onDrivingChanged: if (driving) shown = false }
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
                property bool canInspect: root.full && car.parked && !car.wrong && !sheet.shown && stage.kind === "parked" && stage.lit
                onCanInspectChanged: if (!canInspect) wheel.corner = -1
                onVisibleChanged: if (!visible) apart = false
                enabled: !car.driving
                anchors.fill: parent
                WheelNote { id: wheel }
                opacity: car.driving ? 0 : 1; visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: 400 } }
                Row {
                    x: 38; y: 748; spacing: 11
                    opacity: 0.55 + 0.45 * page.enter
                    transform: Translate { y: 11 * (1 - page.enter) + 12 * page.expand }
                    Repeater { model: standing.corners || !root.parkedKeys ? [] : root.parkedKeys.split(","); Fact {
                        key: modelData; interactive: key === "tyres"
                        onTapped: { wheel.corner = -1; standing.apart = true }
                    } }
                    Repeater { model: standing.corners ? 4 : 0; Fact {
                        id: tyre
                        label: car.corners[index]; shown: car.pressure(index); unit: "bar"; wrong: car.tyres[index].low
                        visible: !(wrong && car.low.length === 1 && page.pointed)
                        interactive: !car.low.length
                        property real lift: 0
                        transform: Translate { y: lift }
                        Component.onCompleted: if (standing.apart && !car.wrong) enter.start()
                        SequentialAnimation { id: enter
                            PropertyAction { property: "lift"; target: tyre; value: 12 }
                            PauseAnimation { duration: index * 35 }
                            NumberAnimation { property: "lift"; target: tyre; to: 0; duration: 185; easing.type: Easing.OutCubic }
                        }
                        onTapped: {
                            if (standing.canInspect && car.tyres[index].known) wheel.show(index)
                            standing.apart = false
                        }
                    } }
                }
            }
            Item {
                anchors.fill: parent
                opacity: car.driving && !page.race ? 1 : 0; visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: 400 } }
                // the ends of the ring
                Say { visible: page.ringed; x: 66 - width; y: 622; size: 24; color: look.low; text: "0" }
                Say { visible: page.ringed; x: 682; y: 622; size: 24; color: look.low; text: car.figure.most }
                Figure { y: 650 }
                Row { x: 38; y: 760; spacing: 11; Repeater { model: root.driveKeys ? root.driveKeys.split(",") : []; Fact { key: modelData } } }
                Kilometres { visible: car.traced; x: 551; y: 760 }
            }
            Rectangle {
                anchors.fill: parent; color: "#000000"; opacity: (1 - sheet.away) * 0.48; visible: sheet.visible
                MouseArea { anchors.fill: parent; onPressed: root.felt("veil pressed") }
            }
            Sheet { id: sheet }
        }
        property bool ringed: stage.kind === "road" && stage.lit && car.figure.known && car.figure.most !== ""
    }
}
