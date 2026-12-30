// SPDX-License-Identifier: MIT
// The car on the road, from behind. The road, the camera and the light on the ground follow the look. Until the program has unpacked the sheets
// of the moving road, and on a unit that does not take them, the road stands still.
import QtQuick 2.0
import "Maths.js" as Maths

Item {
    id: drive
    objectName: "driving"
    property string mode                       // of this road; both stay as they are, another road is another scene
    property string scene
    property string name: mode + "-" + scene
    property bool sound: far.status === Image.Ready
    property bool seen: stage.up > 0
    onSeenChanged: if (seen) { settle.start(); outrun.start() }

    property bool rough: mode === "offroad"
    property bool dark: scene === "dusk" || scene.indexOf("night") >= 0
    property bool night: scene.indexOf("night") >= 0
    property bool snow: scene.indexOf("snow") === 0
    property bool rain: scene.indexOf("rain") === 0
    property int low: car.low.length ? car.lowest : -1

    // ---- the moving road ----
    property string files: {                   // where its sheets are, as a URL; "" while there are none, or those of another road
        var path = root.roadFiles.replace(/\\/g, "/")
        return root.scenery < 2 || path.split("/").pop() !== name ? "" : path.indexOf("file:") === 0 ? path : "file:///" + path.replace(/^\/+/, "")
    }
    property bool torn: false                  // a sheet cannot be read: the still picture stays
    property bool rolls: false                 // all of them are there
    onFilesChanged: { rolls = false; torn = false }
    Timer {
        interval: 100; repeat: true; running: way.item !== null && !drive.rolls
        onTriggered: if (!stage.any(way.item, Image.Loading)) { if (stage.any(way.item, Image.Error)) drive.torn = true; else drive.rolls = true }
    }

    // ---- the camera ----
    property real lift: mode === "dynamic" ? root.full ? 22 : 26 : 0     // room for the Polestar display
    property real up: (root.full ? 34 : 200) + lift
    property real away: 1                      // while the picture settles after the start
    NumberAnimation { id: settle; target: drive; property: "away"; from: 1; to: 0; duration: 1500; easing.type: Easing.OutCubic }
    property real cam: look.modes[mode].cam * (1 + 0.16 * away)
    property real wave: 0                      // a light runs from the car to the horizon at the start
    NumberAnimation { id: outrun; target: drive; property: "wave"; from: 0; to: 1; duration: 1150; easing.type: Easing.InQuad }
    clip: true

    // ---- everything that moves comes from the metres driven: road, tyres, rain, snow, spray, and the ground under each wheel ----
    property real pace: rolls ? Math.max(0, car.speed) / 3.6 : 0
    Behavior on pace { NumberAnimation { duration: car.speed < 0 ? 4000 : 700 } }       // with no speed the road rolls out
    property real gone: 0                      // 60 is a whole number of loops of each road
    property real metres: 0                    // the same without an end
    property real seconds: 0
    property real turned: 0                    // of the tyres, in pictures: 64 in a turn, a tyre rolls 2.21 m in one
    property real step: Maths.rest(gone / (rough ? 0.4 : 1), 30)         // which picture of the loop
    property real soft: Math.max(0, Math.min(1, (pace * 3.6 - 30) / 35))      // the shutter: 0 up to 30 km/h, 1 from 65
    property real blur: Math.max(0, Math.min(1, (pace * 3.6 - 2) / 8))        // of the tread, from 2 to 10 km/h
    property real beat: 0
    property real last: 0
    NumberAnimation on beat { from: 0; to: 1; duration: 1000; loops: Animation.Infinite; running: drive.seen && (drive.pace > 0 || drive.rain || drive.snow) }
    onBeatChanged: {
        var now = Date.now(), t = Math.max(0, Math.min(0.25, (now - last) / 1000)), way = t * pace     // the unit may set its clock back
        last = now; seconds += t; metres += way; gone = Maths.rest(gone + way, 60); turned = Maths.rest(turned + way * 28.94, 16)
        for (var rest = t; rest > 0; rest -= 0.008) ride(Math.min(rest, 0.008))
    }
    // The wheels follow the ground, the springs keep most of it from the body, which rises and leans slowly.
    property real rough1: 0                    // under each wheel, -1 to 1: rear left, rear right, front left, front right
    property real rough2: 0
    property real rough3: 0
    property real rough4: 0
    property real body: 0
    property real bodySpeed: 0
    property real lean: 0
    property real leanSpeed: 0
    property real bump: rough ? 2.0 : 0.5
    property real bodyY: -body * bump * 1.6
    property real bodyLean: lean * (rough ? 0.34 : 0.10)
    function ground(s, side) { return 0.34 * Maths.sine(s * 0.349 + side * 0.5) + 0.22 * Maths.sine(s * 0.203 + side * 0.9) + 0.26 * Maths.sine(s * 1.31 + side * 1.9) + 0.18 * Maths.sine(s * 2.9 + side * 2.6) }
    function ride(t) {
        var s = metres * (rough ? 2.2 : 1)
        rough1 = ground(s, 0); rough2 = ground(s, 1); rough3 = ground(s + 2.702, 0); rough4 = ground(s + 2.702, 1)
        bodySpeed += t * (57 * ((rough1 + rough2 + rough3 + rough4) / 4 - body) - 6 * bodySpeed); body += t * bodySpeed
        leanSpeed += t * (57 * ((rough1 + rough3 - rough2 - rough4) / 4 - lean) - 6 * leanSpeed); lean += t * leanSpeed
    }

    // ---- lamps, and the car that can be looked through ----
    property real lit: car.lamps ? 1 : 0       // the lamps as they come on: 0 to 1
    Behavior on lit { NumberAnimation { duration: car.lamps ? 1000 : 500 } }
    property real beam: Math.max(0, Math.min(1, (lit - 0.45) / 0.55))
    property real through: low >= 0 ? 1 : 0    // so that every wheel is seen
    Behavior on through { NumberAnimation { duration: 700; easing.type: Easing.InOutQuad } }

    Item {
        width: 748; height: 935; y: -drive.up
        transform: Scale { origin.x: 374; origin.y: 643; xScale: drive.cam; yScale: drive.cam }
        Picture { id: far; width: 748; height: 935; source: "far/" + (drive.mode === "dynamic" ? "dyn-" : "plain-") + drive.scene + ".png" }
        // the first picture of the loop: the road goes on from it when it begins to move
        Picture { y: 94.96; width: 748; height: 837.85; source: "run/" + drive.name + "-still.png" }
        Loader {
            id: way
            active: drive.files !== "" && !drive.torn
            opacity: drive.rolls ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 500 } }
            sourceComponent: Item {
                width: 748; height: 935
                function sheet(part) { return drive.files ? drive.files + "-" + part : "" }
                Strip { y: 371.81; width: 748; height: 561; sheet: parent.sheet("b.bmp"); across: 6; down: 5; wide: 341; high: 258; at: drive.step }
                Strip { y: 94.96; width: 748; height: 277.58; sheet: parent.sheet("a.bmp"); across: 4; down: 8; wide: 512; high: 192; at: drive.step }
                Glide { opacity: 1 - drive.soft; visible: opacity > 0; upper: parent.sheet("as"); lower: parent.sheet("bs"); at: drive.step; gap: drive.rough ? 0.4 : 1 }
            }
        }
        // What does not move with the ground: the beam, the light of the tail lamps, the shadow of the car.
        Picture { y: 94.96; width: 748; height: 842.3; opacity: drive.dark ? drive.beam : 1; visible: opacity > 0; source: "run/" + drive.name + "-light.png" }
        Picture { y: 94.96; width: 748; height: 842.3; opacity: 1 - drive.beam; visible: drive.dark && opacity > 0; source: drive.dark ? "run/" + drive.name + "-dark.png" : "" }
        Sky { scene: drive.scene; place: drive.mode; visible: dark && root.full }
        Ground { mode: drive.mode; painted: !drive.rough && !drive.snow; bright: !drive.dark; beam: drive.beam; wave: drive.wave }
        Weather { kind: drive.rain ? "rain" : drive.snow ? "snow" : "clear"; metres: drive.metres; seconds: drive.seconds; pace: drive.pace; night: drive.night }
        // On a dry road, the dark spot under each rear tyre.
        Repeater { model: drive.rain || drive.snow ? 0 : 2
            Picture { x: (index ? 532 : 210) - width / 2; y: 672 - height / 2; width: 148; height: 56; source: "img/contact.png"; opacity: 1 - drive.through; visible: opacity > 0 }
        }
        // Too little air: a light on the road at that corner.
        Picture {
            id: spot
            property bool rear: drive.low > 1
            property bool east: drive.low % 2 === 1
            property real pulse: 1
            SequentialAnimation on pulse { loops: Animation.Infinite; running: drive.low >= 0; NumberAnimation { to: 0.55; duration: 1100; easing.type: Easing.InOutSine } NumberAnimation { to: 1; duration: 1100; easing.type: Easing.InOutSine } }
            visible: drive.low >= 0; opacity: 0.95 * spot.pulse * drive.through
            width: rear ? 300 : 210; height: width * 0.36; x: (rear ? east ? 527 : 217 : east ? 467 : 276) - width / 2; y: (rear ? 674 : 519) - height / 2
            source: "img/glow.png"
        }
        Picture { x: 280 * 748 / 1280; y: 540 * 748 / 1280 + drive.bodyY; rotation: drive.bodyLean; width: 720 * 748 / 1280; height: 700 * 748 / 1280; source: "car/" + drive.name + ".png"; opacity: 1 - 0.66 * drive.through
            // In the picture, which moves with the road: Qt 5.1 paints a canvas again each time its own place changes.
            BodyPaint { panel: "rear"; scene: drive.scene; strength: 1 - drive.through; anchors.fill: parent }
        }
        Shine { mode: drive.mode; scene: drive.scene; y: drive.bodyY; rotation: drive.bodyLean; width: 748; height: 935; at: drive.step; soft: drive.soft; opacity: 1 - drive.through; visible: opacity > 0 }
        Picture { x: 280 * 748 / 1280; y: 540 * 748 / 1280 + drive.bodyY; rotation: drive.bodyLean; width: 720 * 748 / 1280; height: 700 * 748 / 1280; source: drive.through > 0 ? "car/glass.png" : ""; opacity: drive.through }
        Wheels { shown: drive.through > 0; opacity: drive.through; low: drive.low; at: drive.turned; blur: drive.blur; drops: [drive.bump * -0.6 * drive.rough3, drive.bump * -0.6 * drive.rough4, drive.bump * -drive.rough1, drive.bump * -drive.rough2] }
        Turn {
            opacity: 1 - drive.through; visible: opacity > 0; drop1: drive.bump * -drive.rough1; drop2: drive.bump * -drive.rough2; at: drive.turned; blur: drive.blur
            light: drive.rough && !drive.snow ? "mud-" + (drive.scene === "dusk" ? "dusk" : drive.night ? "night" : "day") : drive.scene === "snowday" ? "snow" : drive.night ? "night" : drive.scene === "dusk" ? drive.mode === "dynamic" ? "red" : "dusk" : "day"
        }
        Spray {
            kind: drive.rain ? "wet" : drive.snow ? "snow" : drive.rough ? "dust" : ""; run: Maths.rest(drive.metres * 1.05, 24); opacity: Math.max(0, Math.min(1, (drive.pace - 2) / 18))
            strength: (drive.snow ? 0.66 : drive.rain ? 0.40 : 0.5) * (drive.night ? 0.22 : drive.scene === "dusk" ? 0.42 : 1)
        }
        Weather { front: true; kind: drive.rain ? "rain" : drive.snow ? "snow" : "clear"; metres: drive.metres; seconds: drive.seconds; pace: drive.pace; night: drive.night }
        Item {
            width: 748; height: 935; y: drive.bodyY; rotation: drive.bodyLean
            Picture { x: 280 * 748 / 1280; y: 620 * 748 / 1280; width: 720 * 748 / 1280; height: 420 * 748 / 1280; source: "img/tail.png"; visible: drive.lit === 1 }
            Strip { x: 300 * 748 / 1280; y: 680 * 748 / 1280; width: 680 * 748 / 1280; height: 200 * 748 / 1280; visible: drive.lit > 0 && drive.lit < 1; sheet: "img/tail-on.png"; across: 4; down: 6; wide: 340; high: 100; at: drive.lit * 23 }
        }
        Vapour { scene: drive.scene; width: 748; height: 935; visible: much > 0.01 && drive.low < 0 }
    }
    Vignette { anchors.fill: parent; pale: look.light }
    Foot {}
    // The Polestar display is dark at any hour: by day the top of the picture is made dark for its words.
    Rectangle {
        width: 748; height: root.full ? 300 : 190; visible: drive.mode === "dynamic"; opacity: drive.dark ? 0.45 : 1
        gradient: Gradient { GradientStop { position: 0; color: "#E61A0709" } GradientStop { position: 0.5; color: "#961A0709" } GradientStop { position: 1; color: "#001A0709" } }
    }
    // What the low tyre has, at the end of a line from it.
    Pointer {
        property int kept: 0                   // it fades out with the tyre it had
        property int low: drive.low
        onLowChanged: if (low >= 0) kept = low
        Component.onCompleted: if (low >= 0) kept = low
        property bool rear: kept > 1
        property int hand: kept % 2 ? 1 : -1
        property real wheelY: 643 + ((rear ? 594 : 472) - 643) * drive.cam - drive.up
        shown: low >= 0 && stage.up > 0.5; corner: kept
        spotX: 374 + ([276.4, 467, 217, 526.5][kept] + hand * (rear ? 26 : 12) - 374) * drive.cam; spotY: wheelY - (rear ? 40 : 24)
        bendX: hand > 0 ? 598 : 150; bendY: spotY - (rear ? 40 : 66); endX: hand > 0 ? 716 : 32
    }
    property real part: car.figure.part
    Behavior on part { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } }
    Ring { visible: drive.mode === "comfort" || drive.mode === "eco"; y: root.full ? 612 : 446; rx: root.full ? 300 : 206; flat: root.full ? 0.36 : 0.44; value: drive.part; known: car.figure.known }
    Rose { visible: drive.rough && root.heading >= 0; y: root.full ? 612 : 446; rx: root.full ? 300 : 226; flat: root.full ? 0.36 : 0.44; heading: Math.max(0, root.heading) }
}
