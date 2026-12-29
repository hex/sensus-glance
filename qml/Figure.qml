// SPDX-License-Identifier: MIT
// The one number of the look, in the ring: its name, the number, the unit.
import QtQuick 2.0

Item {
    id: figure
    property int size: 64
    property string label: car.figure.label
    property string shown: car.figure.shown
    property string unit: car.figure.unit
    objectName: "figure"
    width: 748; height: size
    Say { id: name; anchors.right: number.left; anchors.rightMargin: 11; anchors.baseline: number.baseline; size: 26; color: look.lowSoft; text: figure.label }
    Say {
        id: number
        x: 374 - (width + of.width - name.width - 3) / 2; y: figure.size * 0.97 - baselineOffset
        size: figure.size; strong: true; lean: car.mode === "dynamic"; color: look.low; text: figure.shown
    }
    Say { id: of; anchors.left: number.right; anchors.leftMargin: 8; anchors.baseline: number.baseline; size: 26; color: look.lowSoft; text: figure.unit }
}
