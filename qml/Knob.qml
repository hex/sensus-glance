// SPDX-License-Identifier: MIT
// A round button of glass. What is behind it is pale or dark.
import QtQuick 2.0

Item {
    id: knob
    property string icon
    property bool pale: look.light
    signal tapped()
    width: 92; height: 92
    Rectangle {
        id: disc
        anchors.fill: parent; radius: width / 2
        color: knob.pale ? "#73FFFFFF" : "#2BFFFFFF"; border.color: knob.pale ? "#66FFFFFF" : "#33FFFFFF"; border.width: 1
        Image { anchors.centerIn: parent; width: 42; height: 42; smooth: true; source: "img/" + knob.icon + (knob.pale ? "-l" : "") + ".png" }
    }
    Press { artwork: disc; rounding: 46; onClicked: knob.tapped() }
}
