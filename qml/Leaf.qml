// SPDX-License-Identifier: MIT
// One door from above. In its picture it hangs straight down from the hinge at 120, 60.
import QtQuick 2.0

Picture {
    id: leaf
    property int nr: 0
    property bool open: false
    property string part: "leaf"
    property real dx: 0
    property real dy: 0
    property var hinge: [[113, 353], [428.5, 353], [120, 553], [421.5, 553]][nr]
    property real swing: open ? 1 : 0
    Behavior on swing { NumberAnimation { duration: 950; easing.type: Easing.InOutCubic } }
    x: hinge[0] - 120 + dx * swing; y: hinge[1] - 60 + dy * swing; width: 240; height: 270; antialiasing: true; source: "img/above/" + part + "-" + nr + ".png"
    visible: swing > 0.05; opacity: Math.min(1, swing * 5)
    transform: [ Scale { origin.x: 120; xScale: 0.35 + 0.65 * leaf.swing }, Rotation { origin.x: 120; origin.y: 60; angle: (leaf.nr % 2 ? -1 : 1) * 50 * leaf.swing } ]
}
