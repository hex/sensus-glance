// SPDX-License-Identifier: MIT
// All four tyres whole, for the car that can be looked through. The one with too little air glows.
import QtQuick 2.0

Item {
    id: wheels
    property bool shown: false                 // the sheets are loaded only while they are needed
    property int low: -1                       // front left, front right, rear left, rear right
    property real at: 0                        // 0 to 16
    property var drops: [0, 0, 0, 0]
    property real blur: 0                      // 1: too fast for the eye, only the grooves are seen
    property real k: 748 / 1280
    // In the picture: x and y; in the sheet: the row's y; width, height.
    property var spots: [[438, 722, 560, 70, 172], [764, 722, 732, 70, 172], [310, 876, 0, 122, 280], [840, 876, 280, 122, 280]]
    Repeater { model: wheels.shown ? 4 : 0
        Item {
            id: tyre
            property var spot: wheels.spots[index]
            property bool hot: index === wheels.low
            clip: true
            x: spot[0] * wheels.k; y: spot[1] * wheels.k + wheels.drops[index]; width: spot[3] * wheels.k; height: spot[4] * wheels.k; opacity: hot ? 1 : 0.62
            Repeater { model: 2
                Picture { property int nr: (Math.floor(wheels.at) + index) % 16
                    source: "wheel/" + (tyre.hot ? "hot" : "xray") + ".png"; opacity: index ? wheels.at - Math.floor(wheels.at) : 1
                    width: 1952 * wheels.k; height: 904 * wheels.k; visible: wheels.blur < 1; x: -nr * tyre.width; y: -tyre.spot[2] * wheels.k } }
            Picture { visible: wheels.blur > 0; opacity: wheels.blur; source: "wheel/" + (tyre.hot ? "hot" : "xray") + "-fast.png"
                width: 488 * wheels.k; height: 904 * wheels.k; x: -(Math.floor(wheels.at / 4) % 4) * tyre.width; y: -tyre.spot[2] * wheels.k }
        }
    }
}
