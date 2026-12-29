// SPDX-License-Identifier: MIT
// Small crops of the actual roads. The host confirms the selection by setting mode.
import QtQuick 2.0

Item {
    width: 748; height: 856
    Say { x: 32; y: 126; size: 36; strong: true; text: "Driving display"; color: "white" }
    Say { x: 34; y: 186; size: 24; color: look.lowSoft; text: "Choose how Car Data looks while driving." }
    Repeater {
        model: ["comfort", "eco", "dynamic", "offroad"]
        Item {
            id: choice
            property bool selected: root.mode === modelData
            property color accent: look.modes[modelData].accent
            property string hour: ["day", "dusk", "night", "day"][index]
            objectName: "choose" + modelData
            x: 32 + index % 2 * 350; y: 258 + Math.floor(index / 2) * 286
            width: 334; height: 266
            Item {
                id: card
                anchors.fill: parent
                Rectangle { anchors.fill: parent; color: choice.selected ? "#233445" : "#18222D"; radius: 12
                    Behavior on color { ColorAnimation { duration: 180 } } }
                Item {
                    x: 7; y: 7; width: 320; height: 172; clip: true
                    Picture { y: -56; width: 320; height: 400; sourceSize.width: 320; sourceSize.height: 400; source: "far/" + (index === 2 ? "dyn-" : "plain-") + choice.hour + ".png" }
                    Picture { y: -15; width: 320; height: 358; sourceSize.width: 320; sourceSize.height: 358; source: "run/" + modelData + "-" + choice.hour + "-still.png" }
                }
                Say { x: 21; y: 193; size: 30; strong: true; color: "white"; text: ["Comfort", "Eco", "Polestar", "Off Road"][index] }
                Rectangle { x: 274; y: 208; width: 32; height: 32; radius: 16; color: "transparent"; border.width: 2; border.color: choice.accent
                    Rectangle { anchors.centerIn: parent; width: 18; height: 18; radius: 9; color: choice.accent; scale: choice.selected ? 1 : 0
                        Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } } } }
                Rectangle { anchors.fill: parent; radius: 12; color: "transparent"; border.width: 3; border.color: choice.accent; opacity: choice.selected ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 150 } } }
            }
            Press { artwork: card; onClicked: root.wantsLook(modelData) }
        }
    }
}
