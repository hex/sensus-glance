// SPDX-License-Identifier: MIT
// The night above the road or above the parked car: stars, and the moon where it really stands, in its phase of today. At dusk a flock flies past, once.
// The picture is 748 points wide for 140 degrees of the sky, more than a camera would see, so that the moon is there more often.
import QtQuick 2.0

Item {
    id: sky
    objectName: "sky"
    property string scene
    property string place: "comfort"           // whose sky: the look of the road
    property bool parked: false                // the picture of the parked car: it looks at the front of the car, and its sky goes further down
    property bool strip: false                 // of that picture only the last strip of the sky is seen, beside the headline
    property bool dusk: scene === "dusk"
    property bool night: scene === "night"
    // The moon: height and direction in degrees, phase (0 new, 180 full), and how far its north leans to the left. Nobody tells the page yet:
    // it hangs on the car's position, which stays in the program.
    property var moon: null
    property real side: { if (!moon) return 0; var a = (moon.direction - root.heading - (parked ? 136 : 0)) % 360; return a > 180 ? a - 360 : a < -180 ? a + 360 : a }
    property real moonX: 374 + side / 70 * 280
    Behavior on moonX { NumberAnimation { duration: 700; easing.type: Easing.InOutQuad } }
    property real moonY: !moon ? 0 : !parked ? 214 - Math.min(60, moon.height) * 1.15 : strip ? 276 - Math.min(60, moon.height) * 0.3 : 300 - Math.min(60, moon.height) * 2
    // How far down the sky is free, every 34 points from the left edge.
    property var free: parked ? [335, 335, 335, 337, 340, 345, 348, 345, 342, 338, 330, 326, 326, 332, 335, 322, 310, 300, 290, 286, 289, 282, 275]
        : ({ eco: [96, 96, 98, 120, 137, 158, 178, 196, 216, 226, 226, 226, 226, 226, 220, 204, 185, 167, 151, 134, 121, 101, 96], dynamic: [96, 103, 113, 121, 128, 162, 183, 190, 203, 225, 226, 217, 202, 183, 182, 200, 191, 174, 158, 143, 126, 109, 98] })[place]
    function below(x) { return free ? Math.min(free[Math.max(0, Math.min(22, Math.floor(x / 34)))], free[Math.max(0, Math.min(22, Math.ceil(x / 34)))]) : 226 }
    property bool seen: moon !== null && root.heading >= 0 && moon.height > 3 && Math.abs(side) < 66 && (!strip || moonX > 500) && moonY + (strip ? 12 : 20) < below(moonX) && Math.abs(moon.phase - 180) < 165
    property bool dark: dusk || night
    visible: dark

    Picture { y: sky.parked ? 60 : 0; width: 748; height: 240; opacity: sky.night ? 1 : 0.28; source: sky.dark ? "sky/stars-" + (sky.place === "offroad" ? "comfort" : sky.place) + ".png" : "" }
    Loader {
        x: sky.moonX; y: sky.moonY
        active: sky.dark && sky.moon !== null
        opacity: sky.seen ? 1 : 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 900 } }
        sourceComponent: Item {
            Picture { width: 300; height: 300; x: -150; y: -150; source: "sky/moonlight.png"; opacity: (1 - Math.cos(sky.moon.phase * Math.PI / 180)) / 2 * (sky.night ? 1 : 0.6) }
            Item { width: 20; height: 20; x: -10; y: -10; clip: true; rotation: sky.moon.tilt
                Picture { property int nr: Math.round(sky.moon.phase / 6) % 60; width: 200; height: 120; x: -(nr % 10) * 20; y: -Math.floor(nr / 10) * 20; source: "sky/moon.png" } }
        }
    }
    Flock { id: flock; y: sky.strip ? 130 : sky.parked ? 90 : 0; visible: flies }
    Timer { interval: 2500; running: sky.dusk && stage.up === 1; onTriggered: flock.pass() }
}
