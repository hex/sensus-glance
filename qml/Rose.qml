// SPDX-License-Identifier: MIT
// A compass on the ground around the car: up is where the car goes.
import QtQuick 2.0
import "Maths.js" as Maths

Item {
    id: rose
    property real heading: 0
    property real rx: 300
    property real flat: 0.36
    width: 748; height: 14 + rx * flat + 44
    Behavior on heading { RotationAnimation { duration: 900; direction: RotationAnimation.Shortest; easing.type: Easing.InOutQuad } }
    Repeater { model: 24
        Item {
            property real a: (index * 15 - rose.heading) * Math.PI / 180
            property bool main: index % 6 === 0
            property real up: Maths.cosine(a)
            x: 374 + Maths.sine(a) * rose.rx; y: 14 - up * rose.rx * rose.flat
            opacity: Math.max(0, Math.min(1, (0.32 - up) * 5))
            Rectangle { visible: !parent.main; width: index % 3 === 0 ? 7 : 4; height: width * 0.6; radius: height / 2; x: -width / 2; y: -height / 2; color: look.accent; opacity: index % 3 === 0 ? 1 : 0.6 }
            Picture { visible: parent.main; width: 120; height: 64; x: -60; y: -32; source: "img/glow.png"; opacity: 0.5 }
            Say { visible: parent.main; size: 32; strong: true; color: index === 0 ? look.accent : look.low; text: ["N", "E", "S", "W"][index / 6] || ""; x: -width / 2; y: -height / 2 }
        }
    }
}
