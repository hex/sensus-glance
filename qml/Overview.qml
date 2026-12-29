// SPDX-License-Identifier: MIT
// At a glance, including the values that the car has not reported yet.
import QtQuick 2.0

Item {
    width: 748; height: 856
    Say { x: 34; y: 130; width: 680; size: 44; strong: true; color: car.wrong ? look.lowWarn : "white"; text: car.title
        fontSizeMode: Text.HorizontalFit; minimumPixelSize: 28 }
    Say { x: 36; y: 196; width: 680; size: 26; color: look.lowSoft; text: car.second; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 24 }
    Repeater {
        model: ["range", "fuel", "average", "outside", "coolant", "gearbox"]
        Item {
            property var entry: car.table[modelData]
            x: 36 + (index % 3) * 233; y: index < 3 ? 287 : 468
            Image { y: 4; width: 30; height: 30; source: "img/i-" + parent.entry.icon + ".png" }
            Say { x: 40; size: 25; text: parent.entry.label; color: look.lowSoft }
            Reading { id: value; y: 36; size: 46; text: parent.entry.known ? parent.entry.shown : car.dash }
            Say { anchors.left: value.right; anchors.leftMargin: 7; anchors.baseline: value.baseline; size: 24; color: look.lowSoft; text: parent.entry.unit }
        }
    }
    Repeater { model: [259, 436, 610]; Rectangle { x: 36; y: modelData; width: 676; height: 1; color: "#304153" } }
    Say { x: 36; y: 636; size: 28; strong: true; text: "Tyre pressure"; color: look.accent }
    Repeater {
        model: 4
        Item {
            x: 36 + index * 172; y: 701
            Say { size: 24; text: car.corners[index]; color: look.lowSoft }
            Reading { id: pressure; y: 35; size: 40; text: car.pressure(index); color: car.tyres[index].low ? look.lowWarn : "white" }
            Say { anchors.left: pressure.right; anchors.leftMargin: 6; anchors.baseline: pressure.baseline; size: 24; color: look.lowSoft; text: "bar" }
        }
    }
}
