// SPDX-License-Identifier: MIT
// Large touch target for a single diagnostic action.
import QtQuick 2.0

Item {
    id: button
    property string label
    property int pixels: 24
    property color base: "#233142"
    signal tapped()
    Rectangle {
        id: face
        anchors.fill: parent; color: button.base; radius: 11
        Text { anchors.centerIn: parent; text: button.label; font.pixelSize: button.pixels; color: "white" }
    }
    Press { artwork: face; onClicked: button.tapped() }
}
