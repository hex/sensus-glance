// SPDX-License-Identifier: MIT
// Fifteen lights, as over the display of a racing wheel. They follow the turbo.
import QtQuick 2.0

Row {
    id: lights
    property real part: 0                      // 0: all are dark, 1: all are lit
    property int size: 14
    spacing: 9
    Repeater { model: 15
        Rectangle {
            property bool lit: index < Math.round(lights.part * 15)
            property color tone: index < 5 ? "#F4F6FA" : index < 10 ? "#FF3A32" : "#4C8DFF"
            width: lights.size; height: width; radius: width / 2
            color: "#33FFFFFF"; border.width: lit ? 0 : 1; border.color: "#26FFFFFF"
            Rectangle { anchors.centerIn: parent; width: lights.size * 1.6; height: width; radius: width / 2; color: parent.tone; opacity: 0.28; visible: parent.lit }
            Rectangle { anchors.fill: parent; radius: parent.radius; color: parent.tone; opacity: parent.lit ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 90 } } }
        }
    }
}
