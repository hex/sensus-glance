// SPDX-License-Identifier: MIT
// A round button of glass.
import QtQuick 2.0

Rectangle {
    id: knob
    property string icon
    signal tapped()
    width: 92; height: 92; radius: 46
    color: look.glass; border.color: look.rim; border.width: 1
    scale: area.pressed ? 0.92 : 1
    Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    Image { anchors.centerIn: parent; width: 42; height: 42; smooth: true; source: "img/" + knob.icon + look.mark + ".png" }
    MouseArea { id: area; anchors.fill: parent; onClicked: knob.tapped() }
}
