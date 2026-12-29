// SPDX-License-Identifier: MIT
// What the rear window and the black roof reflect: the sky, and what stands beside the road, as it was worked out for the shape of the car
// in that place. Trees and rock slide past in it at speed; at low speed it is their mean, which stands still.
import QtQuick 2.0

Item {
    id: shine
    property string mode
    property string scene
    property real at: 0                        // which picture of the loop, with its part
    property real soft: 0                      // 1: at speed
    property string hour: scene === "dusk" ? "dusk" : scene.indexOf("night") >= 0 ? "" : "day"
    property bool slides: (mode === "eco" || mode === "dynamic") && hour === "day"
    property real much: scene === "rainday" ? 0.45 : scene === "snowday" ? 0.60 : 0.85
    Item {
        x: 280 * 748 / 1280; y: 580 * 748 / 1280; width: 720 * 748 / 1280; height: 380 * 748 / 1280; visible: shine.hour !== ""
        Picture { anchors.fill: parent; opacity: shine.much * (shine.slides ? 1 - shine.soft : 1); visible: opacity > 0; source: shine.hour ? "run/" + shine.mode + "-" + shine.hour + "-m0.png" : "" }
        Strip { anchors.fill: parent; opacity: shine.much * shine.soft; visible: shine.slides && opacity > 0; sheet: shine.slides ? "run/" + shine.mode + "-day-m.png" : ""; across: 4; down: 8; wide: 240; high: 127; at: shine.at; clear: true }
    }
}
