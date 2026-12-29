// SPDX-License-Identifier: MIT
// What stands above the road while nothing is wrong: the speed at one side, the range at the other, no words.
import QtQuick 2.0

Item {
    id: ends
    property real edge: root.full ? 606 : 710          // on the full screen the round button is beside it
    width: 748; height: 110
    Say { id: speed; objectName: "speed"; x: 38; y: 84 - baselineOffset; size: 62; strong: true; text: car.shownSpeed }
    Say { anchors.left: speed.right; anchors.leftMargin: 8; anchors.baseline: speed.baseline; size: 28; strong: true; text: "km/h" }
    Reading { id: range; objectName: "range"; x: ends.edge - width; y: 84 - baselineOffset; size: 62; color: look.ink; text: car.shownRange }
    Image { anchors.right: range.left; anchors.rightMargin: 12; y: 45; width: 38; height: 38; smooth: true; source: "img/i-range" + look.mark + ".png" }
}
