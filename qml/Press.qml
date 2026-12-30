// SPDX-License-Identifier: MIT
// Only the artwork shrinks. The touch target keeps its full size.
// The light is beside the area, not in it: the unit's Qt loses a touch on a MouseArea that has an item inside.
import QtQuick 2.0

MouseArea {
    id: press
    property Item artwork
    property real rounding: 12
    property string name: parent ? parent.objectName : ""       // for the log
    onPressed: root.felt(name + " pressed")
    onClicked: root.felt(name + " tapped")
    anchors.fill: parent
    property real depth: pressed && containsMouse ? 1 : 0
    Behavior on depth { NumberAnimation { duration: press.pressed ? 70 : 160; easing.type: Easing.OutCubic } }
    onDepthChanged: if (artwork) artwork.scale = 1 - 0.05 * depth
    Rectangle { parent: press.parent; anchors.fill: parent; radius: press.rounding; color: "white"; opacity: 0.13 * press.depth }
}
