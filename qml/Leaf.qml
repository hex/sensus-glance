// SPDX-License-Identifier: MIT
// One door from above. In its picture it hangs straight down from the hinge at 120, 60.
import QtQuick 2.0

Picture {
    id: leaf
    property int nr: 0
    property string part: "leaf"
    property bool shade: part === "leafshade"
    property var hinge: [[113, 353], [428.5, 353], [120, 553], [421.5, 553]][nr]
    // The hinge stays put as the shadow lengthens away from the door.
    property real swing: 0
    x: hinge[0] - 120; y: hinge[1] - 60; width: 240; height: 270
    antialiasing: true; source: "img/above/" + part + "-" + nr + ".png"
    visible: opacity > 0
    opacity: part === "leafline" ? Math.max(0, (swing - 0.55) / 0.45) : Math.min(1, swing * 6)
    transform: [
        Scale { origin.x: 120; xScale: 0.35 + 0.65 * leaf.swing },
        Rotation { origin.x: 120; origin.y: 60; angle: (leaf.nr % 2 ? -1 : 1) * 50 * leaf.swing },
        Scale { origin.x: 120; origin.y: 60; yScale: leaf.shade ? 1 + 0.09 * leaf.swing : 1
            xScale: leaf.shade ? 1 + (leaf.nr % 2 ? -0.10 : 0.10) * leaf.swing : 1 }
    ]
}
