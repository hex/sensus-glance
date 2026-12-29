// SPDX-License-Identifier: MIT
// Points at the low tyre in the picture: a ring opens on it, a thin line draws itself to free space, and the pressure comes
// up on its end. It plays once, in a second and a half, and then stands still.
import QtQuick 2.0

Item {
    id: pointer
    property bool shown: false
    property int corner: 0                     // whose pressure it says
    property real spotX: 0                     // what it points at
    property real spotY: 0
    property real bendX: 0                     // where the line turns level
    property real bendY: 0
    property real endX: 0
    property string note: car.others
    property real bar: car.tyres[corner].known ? car.tyres[corner].bar : -1
    property real value: 0                     // the last one known: it stays while the pointer fades out
    onBarChanged: if (bar >= 0) value = bar
    Component.onCompleted: if (bar >= 0) value = bar
    property real usual: 2.6                   // the number runs from here to the value
    property bool east: endX > bendX
    property color tone: look.lowWarn
    property real play: 0
    function part(a, b) { var v = (play - a) / (b - a); v = v < 0 ? 0 : v > 1 ? 1 : v; return 1 - (1 - v) * (1 - v) }
    opacity: shown ? 1 : 0; visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: 250 } }
    onShownChanged: if (shown) run.restart()
    onCornerChanged: if (shown) run.restart()
    SequentialAnimation { id: run; PropertyAction { target: pointer; property: "play"; value: 0 } PauseAnimation { duration: 320 } NumberAnimation { target: pointer; property: "play"; to: 1; duration: 1500 } }

    Repeater { model: 2
        Rectangle { property real k: pointer.part(index * 0.16, 0.5 + index * 0.16); width: 16 + 92 * k; height: width; radius: width / 2; x: pointer.spotX - width / 2; y: pointer.spotY - height / 2; color: "transparent"; border.width: 2.5; border.color: pointer.tone; opacity: k > 0 ? 0.9 * (1 - k) : 0 } }
    Rectangle { property real k: pointer.part(0, 0.2); width: 22 * k; height: width; radius: width / 2; x: pointer.spotX - width / 2; y: pointer.spotY - height / 2; color: "#40000000"; border.width: 2.5; border.color: pointer.tone
        Rectangle { anchors.centerIn: parent; width: 8 * parent.k; height: width; radius: width / 2; color: pointer.tone } }
    Item { id: slope; x: pointer.spotX; y: pointer.spotY; rotation: Math.atan2(pointer.bendY - pointer.spotY, pointer.bendX - pointer.spotX) * 180 / Math.PI; transformOrigin: Item.TopLeft
        property real whole: Math.sqrt((pointer.bendX - pointer.spotX) * (pointer.bendX - pointer.spotX) + (pointer.bendY - pointer.spotY) * (pointer.bendY - pointer.spotY))
        Rectangle { x: 11; y: -4; width: Math.max(0, (slope.whole - 11) * pointer.part(0.12, 0.38)); height: 8; radius: 4; antialiasing: true; color: pointer.tone; opacity: 0.16 }
        Rectangle { x: 11; y: -1.25; width: Math.max(0, (slope.whole - 11) * pointer.part(0.12, 0.38)); height: 2.5; antialiasing: true; color: pointer.tone } }
    Item { property real whole: Math.abs(pointer.endX - pointer.bendX) * pointer.part(0.32, 0.6); x: pointer.east ? pointer.bendX : pointer.bendX - whole; y: pointer.bendY; width: whole
        Rectangle { y: -4; width: parent.width; height: 8; color: pointer.tone; opacity: 0.16 }
        Rectangle { y: -1.25; width: parent.width; height: 2.5; color: pointer.tone } }
    // The number stands on the line, the note hangs below it; both keep to the far end.
    Item { x: Math.min(pointer.bendX, pointer.endX); y: pointer.bendY; width: Math.abs(pointer.endX - pointer.bendX); opacity: pointer.part(0.42, 0.62)
        Item { x: pointer.east ? parent.width - width : 0; width: number.x + number.width + of.width + 7; y: 10 * (1 - pointer.part(0.42, 0.7))
            Picture { width: 50; height: 50; y: -62; source: "img/i-tyre-a.png"; scale: 1 + 0.22 * Math.abs(Math.sin(2 * Math.PI * pointer.part(0.6, 1))) }
            Say { id: number; objectName: "lowPressure"; x: 62; y: -10 - baselineOffset; size: 56; strong: true; color: look.low; text: (pointer.usual + (pointer.value - pointer.usual) * pointer.part(0.55, 1)).toFixed(1) }
            Say { id: of; anchors.left: number.right; anchors.leftMargin: 7; anchors.baseline: number.baseline; size: 26; strong: true; color: look.low; text: "bar" } }
        Say { x: pointer.east ? parent.width - width : 0; y: 7; size: 24; color: look.low; opacity: 0.92 * pointer.part(0.7, 1); text: pointer.note } }
}
