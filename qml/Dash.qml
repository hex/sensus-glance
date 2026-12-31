// SPDX-License-Identifier: MIT
// The Polestar display, on the picture under the car: the shift lights of a racing wheel; for the rest it follows the Performance theme
// of Volvo's driver display: italic numbers, red bands that come out of the dark, a yellow mark at the value.
import QtQuick 2.0
import "Maths.js" as Maths

Item {
    id: dash
    property bool shown: false
    property real away: shown ? 0 : 1
    Behavior on away { NumberAnimation { duration: 310; easing.type: Easing.OutCubic } }
    width: 748; height: root.full ? 222 : 136
    y: parent.height - height * (1 - away); visible: away < 1

    property bool strong: car.figure.known && root.scenery > 0
    property real part: car.figure.part        // the turbo, or while it is not known the fuel use on average
    Behavior on part { NumberAnimation { duration: 450; easing.type: Easing.OutCubic } }
    // As a drive starts everything runs once to its end and back to the value, as the needles of a car do. A change of the look does not start it.
    property real sweep: 0
    property bool driving: car.driving
    onDrivingChanged: if (driving && car.mode === "dynamic") begin.restart()
    SequentialAnimation { id: begin
        PropertyAction { target: dash; property: "sweep"; value: 0 } PauseAnimation { duration: 180 }
        NumberAnimation { target: dash; property: "sweep"; to: 1; duration: 620; easing.type: Easing.InOutQuad }
        NumberAnimation { target: dash; property: "sweep"; to: 0; duration: 760; easing.type: Easing.InOutCubic } }
    // Too cold to be driven hard, right, too hot. The other numbers have no such colour.
    function tone(key) {
        var from = { coolant: 70, gearbox: 50 }[key], to = { coolant: 110, gearbox: 120 }[key], n = key === "coolant" ? root.coolant : root.gearbox
        if (from === undefined) return key === "outside" && root.outside < 4 ? "#4C8DFF" : "#6E747C"
        return n < from ? "#4C8DFF" : n > to ? "#FF3A32" : "#2FCB6B"
    }

    function room(key) { return key === "fuel" || key === "average" ? 196 : key === "tyres" ? 160 : 150 }      // for one of the numbers at the foot
    function place(index) { var x = 28; for (var i = 0; i < index; i++) x += room(car.facts[i]); return x }

    Loader {
        id: band
        anchors.fill: parent
        active: dash.strong
        property real value: Math.max(dash.part, dash.sweep)
        property bool wide: root.full > 0
        sourceComponent: Canvas {
            property real value: band.value
            property bool wide: band.wide
            onValueChanged: requestPaint()
            onWideChanged: requestPaint()
            // A band that rises towards the middle: red up to the value and out of black, a yellow mark at the value, white ticks below.
            function draw(g, from, to, foot, low, high) {
                var w = to - from, at = from + w * value, i, f, x
                function rise(x) { return low + (high - low) * Maths.power((x - from) / w, 1.3) }
                function shape(end) { g.beginPath(); g.moveTo(from, foot); for (i = 0; i <= 20; i++) { x = from + (end - from) * i / 20; g.lineTo(x, foot - rise(x)) } g.lineTo(end, foot); g.closePath() }
                shape(to); g.fillStyle = "rgba(255,255,255,0.07)"; g.fill()
                if (value > 0.01) {
                    f = g.createLinearGradient(from, 0, at, 0); f.addColorStop(0, "rgba(150,14,16,0.10)"); f.addColorStop(0.55, "rgba(214,24,24,0.75)"); f.addColorStop(1, "#FF3A32")
                    shape(at); g.fillStyle = f; g.fill()
                }
                for (i = 0; i <= 15; i++) { x = from + w * i / 15; g.fillStyle = i % 5 ? "rgba(255,255,255,0.45)" : "#FFFFFF"; g.fillRect(x - 1, foot + 3, 2, i % 5 ? 4 : 8) }
                g.beginPath(); g.moveTo(at - 2.5, foot + 4); g.lineTo(at + 2.5, foot + 4); g.lineTo(at + 2.5, foot - rise(at) - 6); g.lineTo(at - 2.5, foot - rise(at) - 6); g.closePath(); g.fillStyle = "#FFD400"; g.fill()
            }
            onPaint: {
                var g = getContext("2d"); g.reset(); g.clearRect(0, 0, width, height)
                if (wide) draw(g, 30, 266, 150, 5, 44); else draw(g, 214, 534, 120, 4, 15)
            }
        }
    }
    Lights { objectName: "lights"; visible: car.turbo.known; part: Math.max(car.turbo.part, dash.sweep); anchors.horizontalCenter: parent.horizontalCenter; y: root.full ? 19 : 14; size: root.full ? 14 : 13 }

    Item {
        anchors.fill: parent
        visible: root.full
        Say { x: 370 - contentWidth / 2; y: 131 - baselineOffset; width: 160; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 60; size: 104; lean: true; color: look.low; text: car.shownSpeed }
        Say { x: 370 - width / 2; y: 133; size: 24; lean: true; color: look.lowSoft; text: "km/h" }
        Item {
            objectName: "figure"
            property string label: car.figure.label
            property string shown: car.figure.shown
            property string unit: car.figure.unit
            width: 270; height: 100
            Say { id: name; x: 30; y: 92 - baselineOffset; size: 24; color: look.lowSoft; text: parent.label }
            Reading { id: number; anchors.left: name.right; anchors.leftMargin: 10; anchors.baseline: name.baseline; size: 40; lean: true; color: look.low; text: parent.shown }
            Say { anchors.left: number.right; anchors.leftMargin: 7; anchors.baseline: name.baseline; size: 24; color: look.lowSoft; text: parent.unit }
        }
        // The fuel use of the last kilometre: the number, and a bar for each kilometre before it, the newest at the end. What is above the average
        // is red, what is below is white.
        Item {
            anchors.fill: parent
            visible: car.table.fuel.known
            Say { id: per; x: 718 - width; y: 92 - baselineOffset; size: 24; color: look.lowSoft; text: "l/100" }
            Reading { anchors.right: per.left; anchors.rightMargin: 7; anchors.baseline: per.baseline; size: 40; lean: true; color: look.low; text: car.table.fuel.shown }
            Image { x: 482; y: 64; width: 30; height: 30; smooth: true; source: "img/i-fuel.png" }
            Item {
                id: trace
                x: 482; y: 100; width: 236; height: 60; clip: true
                property real most: 20
                property real usual: root.fuelAverage < 0 ? most : root.fuelAverage / 10
                Repeater { model: 30
                    Rectangle {
                        property int nr: index - 30 + car.uses.length          // the newest is at the end
                        property real own: nr < 0 ? 0 : car.uses[nr]
                        property real used: dash.sweep > 0 ? Math.max(own, trace.most * dash.sweep * (0.35 + 0.65 * index / 29)) : own
                        x: index * 7.9; width: 5; y: 50 - height; height: Math.max(2, 46 * Math.min(1, used / trace.most)); antialiasing: true
                        color: root.fuelAverage >= 0 && used > trace.usual ? "#FF3A32" : "#F2F4F7"; opacity: (used < 0.05 ? 0.25 : 1) * (0.18 + 0.82 * index / 29)
                    }
                }
                Rectangle { visible: root.fuelAverage >= 0; y: 49 - 46 * Math.min(1, trace.usual / trace.most); width: 236; height: 2; color: "#FFD400"; opacity: 0.9 }
            }
        }
        Repeater { model: car.mode === "dynamic" && root.driveKeys ? root.driveKeys.split(",") : []
            Item {
                property string label: car.table[modelData].label
                property string shown: car.table[modelData].shown
                property string unit: car.table[modelData].unit
                objectName: "fact"
                x: dash.place(index); y: 172; width: dash.room(modelData); height: 38
                Rectangle { x: 4; y: 3; width: 4; height: 32; radius: 2; color: dash.tone(modelData); Behavior on color { ColorAnimation { duration: 270 } } }
                Image { x: 20; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; smooth: true; source: "img/i-" + car.table[modelData].icon + ".png" }
                Reading { id: number; x: 56; anchors.verticalCenter: parent.verticalCenter; size: 32; lean: true; color: look.low; text: parent.shown }
                Say { anchors.left: number.right; anchors.leftMargin: 6; anchors.baseline: number.baseline; size: 24; color: look.lowSoft; text: parent.unit }
            }
        }
    }
}
