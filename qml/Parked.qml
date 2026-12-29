// SPDX-License-Identifier: MIT
// The car where it stands, with all shut: at a lake, whose water, mist and clouds move slowly.
import QtQuick 2.0

Item {
    id: parked
    property string scene
    property bool sound: picture.status === Image.Ready
    property bool seen: stage.up > 0
    property real k: 748 / 1280
    clip: true
    // All is shut again: the indicators answer. The picture of the open car was there until now.
    onSeenChanged: if (seen && stage.before === "above") wink.start()

    property real lit: car.lamps ? 1 : 0       // the lamps as they come on: 0 to 1
    Behavior on lit { NumberAnimation { duration: car.lamps ? 1300 : 650 } }
    function part(a, b) { var v = (lit - a) / (b - a); v = v < 0 ? 0 : v > 1 ? 1 : v; return 1 - (1 - v) * (1 - v) }
    property real breath: 1
    SequentialAnimation on breath { loops: Animation.Infinite; running: parked.seen; NumberAnimation { to: 1.028; duration: 9000; easing.type: Easing.InOutSine } NumberAnimation { to: 1; duration: 9000; easing.type: Easing.InOutSine } }
    property real seconds: 0
    NumberAnimation on seconds { from: 0; to: 3600; duration: 3600000; loops: Animation.Infinite; running: parked.seen && air.kind !== "clear" }

    Item {
        width: 748; height: 935; y: root.full ? -44 : -236
        transform: Scale { origin.x: 410; origin.y: 520; xScale: parked.breath; yScale: parked.breath }
        Picture { id: picture; anchors.fill: parent; source: "img/p-" + parked.scene + ".png" }
        Calm { scene: parked.scene; running: parked.seen }
        Sky { parked: true; strip: !root.full; scene: parked.scene }
        // The beam: it opens from the bumper outwards over the ground, after the lamps.
        Picture { property real k: parked.part(0.56, 1); y: 1000 * parked.k; width: 748; height: 600 * parked.k; source: "img/pool.png"; visible: opacity > 0
            opacity: parked.scene === "day" || parked.scene.indexOf("snow") === 0 ? 0 : parked.scene === "rainday" ? 0.5 * k : k
            transform: Scale { origin.x: 210; origin.y: 0; xScale: 0.55 + 0.45 * parked.part(0.56, 1); yScale: 0.30 + 0.70 * parked.part(0.56, 1) } }
        // The lamps: the hammer from the grille outwards, then one projector after the other.
        Picture { y: 720 * parked.k; width: 748; height: 300 * parked.k; source: "img/lamps-rest.png"; opacity: parked.part(0.25, 0.85); visible: opacity > 0 }
        Picture { y: 720 * parked.k; width: 748; height: 300 * parked.k; source: "img/lamps.png"; visible: parked.lit === 1 }
        Strip { x: 80 * parked.k; y: 810 * parked.k; width: 520 * parked.k; height: 160 * parked.k; visible: parked.lit > 0 && parked.lit < 1; sheet: "img/lamps-on.png"; across: 4; down: 6; wide: 260; high: 80; at: parked.lit * 23 }
        // The indicator in the mirror: dark, but for two blinks, each of which fills it from left to right.
        Strip { id: blink; x: 770 * parked.k; y: 735 * parked.k; width: 120 * parked.k; height: 60 * parked.k; sheet: "img/blink.png"; across: 4; down: 3; wide: 120; high: 60; count: 12; clear: true; opacity: 0; visible: opacity > 0 }
        SequentialAnimation { id: wink; loops: 2
            PropertyAction { target: blink; property: "at"; value: 0 } PropertyAction { target: blink; property: "opacity"; value: 1 }
            NumberAnimation { target: blink; property: "at"; to: 11; duration: 260 } PauseAnimation { duration: 160 }
            NumberAnimation { target: blink; property: "opacity"; to: 0; duration: 90 } PauseAnimation { duration: 210 } }
    }
    Weather { id: air; kind: parked.scene.indexOf("rain") === 0 ? "rain" : parked.scene.indexOf("snow") === 0 ? "snow" : "clear"; seconds: parked.seconds }
    Vignette { anchors.fill: parent; pale: look.light }
    // Only the daytime tile puts dark text across the mountain ridge.
    Picture { width: 420; height: 164; source: !root.full && parked.scene === "day" ? "img/parked-title.png" : "" }
    Foot {}
}
