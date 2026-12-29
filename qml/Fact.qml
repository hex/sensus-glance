// SPDX-License-Identifier: MIT
// One number of the car: its icon and name, and under them the number and its unit.
import QtQuick 2.0

Item {
    id: fact
    property string key                        // of car.table; or the four below, by themselves
    property string icon: key ? car.table[key].icon : ""
    property string label: key ? car.table[key].label : ""
    property string shown: key ? car.table[key].shown : ""
    property string unit: key ? car.table[key].unit : ""
    property bool wrong: false
    property bool interactive: false
    signal tapped()
    objectName: "fact"
    width: 160; height: 92
    Item {
        id: content
        anchors.fill: parent
        Image { visible: fact.icon !== ""; y: 4; width: 28; height: 28; smooth: true; source: fact.icon ? "img/i-" + fact.icon + (fact.wrong ? "-w" : "") + ".png" : ""; opacity: fact.wrong ? 1 : 0.88 }
        Say { x: fact.icon ? 36 : 0; size: 24; color: fact.wrong ? look.lowWarn : look.lowSoft; text: fact.label }
        Reading { id: number; y: 30; color: fact.wrong ? look.lowWarn : look.low; text: fact.shown }
        Say { anchors.left: number.right; anchors.leftMargin: 6; anchors.baseline: number.baseline; size: 24; color: look.lowSoft; text: fact.unit }
        Say { visible: fact.interactive && fact.key === "tyres"; x: 113; y: -3; size: 26; color: look.lowSoft; text: "›" }
    }
    Press { enabled: fact.interactive; artwork: content; name: fact.key || fact.label; onClicked: fact.tapped() }
}
