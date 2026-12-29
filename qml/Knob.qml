// SPDX-License-Identifier: MIT
// A round button of glass. What is behind it is pale or dark.
import QtQuick 2.0

Rectangle {
    id: knob
    property string icon
    property bool pale: look.light
    signal tapped()
    width: 92; height: 92; radius: 46
    color: pale ? "#73FFFFFF" : "#2BFFFFFF"; border.color: pale ? "#66FFFFFF" : "#33FFFFFF"; border.width: 1
    scale: area.pressed ? 0.92 : 1
    Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    Image { anchors.centerIn: parent; width: 42; height: 42; smooth: true; source: "img/" + knob.icon + (knob.pale ? "-l" : "") + ".png" }
    MouseArea { id: area; anchors.fill: parent; onClicked: knob.tapped() }
}
