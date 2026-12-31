// SPDX-License-Identifier: MIT
// The fuel use of the last kilometres, in the place of a number: a bar for each, the newest at the right end, the older ones fainter.
// A bar above the average has the colour of the look. The line is the average.
import QtQuick 2.0

Item {
    id: kilometres
    property string label: "Last " + car.uses.length + " km"
    objectName: "kilometres"
    width: 160; height: 92
    Say { size: 24; color: look.lowSoft; text: kilometres.label }
    Item {
        id: field
        property real most: 16                 // l/100 km: what a bar of the full height stands for, and more than that has the same
        property bool compared: root.fuelAverage >= 0
        property real usual: root.fuelAverage / 10
        y: 38; width: 160; height: 46
        Repeater { model: 30
            Rectangle {
                property int nr: index - 30 + car.uses.length
                property real used: nr < 0 ? 0 : car.uses[nr]
                objectName: "kilometre"
                visible: nr >= 0
                x: index * 16 / 3; width: 3.7; y: 46 - height; height: Math.max(3, 46 * Math.min(1, used / field.most)); antialiasing: true
                color: field.compared && used > field.usual ? look.accent : look.low; opacity: 0.35 + 0.65 * index / 29
            }
        }
        Rectangle { visible: field.compared; y: 46 * (1 - Math.min(1, field.usual / field.most)); width: 160; height: 1; color: look.low; opacity: 0.55 }
    }
}
