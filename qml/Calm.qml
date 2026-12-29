// SPDX-License-Identifier: MIT
// What moves behind the parked car, slowly and all the time: the lake ripples, the mist drifts over it, thin clouds pass.
import QtQuick 2.0

Item {
    id: calm
    property string scene
    property bool running
    property bool wet: scene.indexOf("rain") === 0
    property bool snowy: scene.indexOf("snow") === 0
    property bool dark: scene.indexOf("night") >= 0
    property bool grey: wet || snowy           // one closed cover of clouds
    property real k: 748 / 1280
    property real ripple: 0
    property real drift: 0
    property real wind: 0
    width: 748; height: 935
    NumberAnimation on ripple { from: 0; to: 36; duration: 9000; loops: Animation.Infinite; running: calm.running }
    NumberAnimation on drift { from: 0; to: 36; duration: 42000; loops: Animation.Infinite; running: calm.running }
    NumberAnimation on wind { from: 0; to: 1; duration: calm.grey ? 150000 : 330000; loops: Animation.Infinite; running: calm.running }
    Item {
        y: calm.wet ? 60 : 8; width: 748; height: calm.grey ? 335 : 320; clip: true
        opacity: calm.dark ? 0.10 : calm.wet ? 0.34 : calm.snowy ? 0.55 : calm.scene === "dusk" ? 0.42 : 0.75
        Repeater { model: 2; Picture { x: (index - calm.wind) * 1160; width: 1160; height: parent.height; source: "img/" + (calm.grey ? "cover" : calm.scene === "dusk" ? "clouds-dusk" : "clouds") + ".png" } }
    }
    Strip { y: 536 * calm.k; width: 600 * calm.k; height: 196 * calm.k; sheet: "img/mist-lake.png"; across: 6; down: 6; wide: 302; high: 100; count: 36; at: calm.drift; clear: true; opacity: calm.dark ? 0.16 : calm.scene === "dusk" ? 0.34 : 0.62 }
    Strip { y: 722 * calm.k; width: 292 / 0.7 * calm.k; height: 228 / 0.7 * calm.k; sheet: "img/water-" + calm.scene + "-l.png"; across: 6; down: 6; wide: 294; high: 230; count: 36; at: calm.ripple }
    Strip { x: 748 - width; y: 722 * calm.k; width: 64 / 0.7 * calm.k; height: 222 / 0.7 * calm.k; sheet: "img/water-" + calm.scene + "-r.png"; across: 6; down: 6; wide: 66; high: 224; count: 36; at: calm.ripple }
}
