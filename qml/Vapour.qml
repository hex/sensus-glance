// SPDX-License-Identifier: MIT
// What comes out of the tail pipes behind the car on the road when it is cold: thicker the colder it is, blown away at speed.
import QtQuick 2.0
import "Maths.js" as Maths

Item {
    id: vapour
    property string scene
    property real cold: root.outside === -100 ? 0 : Math.max(0, Math.min(1, (11 - root.outside) / 13))
    property real blown: Math.max(0, Math.min(1, (car.speed - 6) / 26))
    property real much: cold * (1 - blown) * (scene.indexOf("night") >= 0 ? 0.60 : scene === "dusk" ? 0.80 : 0.95)
    Behavior on much { NumberAnimation { duration: 1600 } }
    opacity: much; visible: opacity > 0.01
    property real at: 0
    NumberAnimation on at { from: 0; to: 30; duration: 2500; loops: Animation.Infinite; running: vapour.visible }
    Repeater { model: vapour.cold > 0 ? [[253.6, 0], [494.4, 13]] : []
        Strip { x: modelData[0] - 146; y: 622 - 294; width: 292; height: 365; sheet: "img/vapour-back.png"; across: 6; down: 5; wide: 144; high: 180; at: Maths.rest(vapour.at + modelData[1], 30); clear: true } }
}
