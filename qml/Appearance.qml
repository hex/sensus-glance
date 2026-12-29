// SPDX-License-Identifier: MIT
// Small crops of the actual roads. The host confirms the selection by setting mode.
import QtQuick 2.0

Item {
    width: 748; height: 856
    Say { x: 32; y: 126; size: 36; strong: true; text: "Driving display"; color: "white" }
    Say { x: 32; y: 635; size: 32; strong: true; color: "white"; text: "XC40 exterior" }
    Say { x: 690 - width; y: 641; size: 24; color: look.lowSoft; text: root.paintSaved ? "Manual selection" : "Not saved" }
    Row {
        x: 26; y: 694
        Repeater {
            model: root.finishes
            Item {
                id: swatch
                objectName: "paint" + modelData
                property bool selected: root.paintIndex === index
                width: 139; height: 142
                Item {
                    id: chip
                    anchors.fill: parent
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 80; height: 80; radius: 40; color: "transparent"
                        border.width: 3; border.color: swatch.selected ? look.accent : "transparent"
                        Rectangle {
                            anchors.centerIn: parent; width: 64; height: 64; radius: 32
                            gradient: Gradient {
                                GradientStop { position: 0; color: Qt.lighter(root.paints[index], 1.7) }
                                GradientStop { position: 0.47; color: root.paints[index] }
                                GradientStop { position: 1; color: Qt.darker(root.paints[index], 1.45) }
                            }
                        }
                    }
                    Say { anchors.horizontalCenter: parent.horizontalCenter; y: 89; size: 24; strong: swatch.selected; color: swatch.selected ? "white" : look.lowSoft; text: modelData }
                }
                Press {
                    artwork: chip
                    onClicked: {
                        root.paintIndex = index
                        root.wantsPaint(index)
                    }
                }
            }
        }
    }
    Repeater {
        model: ["comfort", "eco", "dynamic", "offroad"]
        Item {
            id: choice
            property bool selected: root.mode === modelData
            property color accent: look.modes[modelData].accent
            property string hour: ["day", "dusk", "night", "day"][index]
            objectName: "choose" + modelData
            x: 32 + index % 2 * 350; y: 190 + Math.floor(index / 2) * 218
            width: 334; height: 201
            Item {
                id: card
                anchors.fill: parent
                Rectangle { anchors.fill: parent; color: choice.selected ? "#233445" : "#18222D"; radius: 12
                    Behavior on color { ColorAnimation { duration: 180 } } }
                Item {
                    x: 7; y: 7; width: 320; height: 128; clip: true
                    Picture { y: -79; width: 320; height: 400; sourceSize.width: 320; sourceSize.height: 400; source: "far/" + (index === 2 ? "dyn-" : "plain-") + choice.hour + ".png" }
                    Picture { y: -38; width: 320; height: 358; sourceSize.width: 320; sourceSize.height: 358; source: "run/" + modelData + "-" + choice.hour + "-still.png" }
                }
                Say { x: 21; y: 142; size: 30; strong: true; color: "white"; text: ["Comfort", "Eco", "Polestar", "Off Road"][index] }
                Rectangle { x: 274; y: 151; width: 32; height: 32; radius: 16; color: "transparent"; border.width: 2; border.color: choice.accent
                    Rectangle { anchors.centerIn: parent; width: 18; height: 18; radius: 9; color: choice.accent; scale: choice.selected ? 1 : 0
                        Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } } } }
                Rectangle { anchors.fill: parent; radius: 12; color: "transparent"; border.width: 3; border.color: choice.accent; opacity: choice.selected ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 150 } } }
            }
            Press { artwork: card; onClicked: root.wantsLook(modelData) }
        }
    }
}
