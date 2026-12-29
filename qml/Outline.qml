// SPDX-License-Identifier: MIT
// A thin line that draws itself round a part of the picture. The points are in the picture's own size, 1280 by 1600.
import QtQuick 2.0

Item {
    id: outline
    property var points: []
    property bool shown: false
    property real k: 748 / 1280
    property real drawn: 0
    property var box: { var a = 9999, b = 9999, c = 0, d = 0, i; for (i = 0; i < points.length; i++) { a = Math.min(a, points[i][0]); b = Math.min(b, points[i][1]); c = Math.max(c, points[i][0]); d = Math.max(d, points[i][1]) } return [a * k - 10, b * k - 10, (c - a) * k + 20, (d - b) * k + 20] }
    x: box[0]; y: box[1]; width: box[2]; height: box[3]
    opacity: shown ? 1 : 0; visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: 250 } }
    onShownChanged: if (shown) run.restart()
    onDrawnChanged: line.requestPaint()
    SequentialAnimation { id: run; PropertyAction { target: outline; property: "drawn"; value: 0 } PauseAnimation { duration: 420 } NumberAnimation { target: outline; property: "drawn"; to: 1; duration: 900; easing.type: Easing.InOutQuad } }
    Canvas { id: line; anchors.fill: parent
        onPaint: {
            var g = getContext("2d"), n = outline.points.length, all = 0, i, j, a, b, d, rest, part; g.reset(); g.clearRect(0, 0, width, height); if (!n || !outline.drawn) return
            function far(a, b) { return Math.sqrt((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1])) }
            for (i = 0; i < n; i++) all += far(outline.points[i], outline.points[(i + 1) % n])
            g.lineJoin = "round"; g.lineCap = "round"
            for (j = 0; j < 2; j++) {
                rest = all * outline.drawn; g.beginPath(); g.moveTo(outline.points[0][0] * outline.k - outline.box[0], outline.points[0][1] * outline.k - outline.box[1])
                for (i = 0; i < n && rest > 0; i++) { a = outline.points[i]; b = outline.points[(i + 1) % n]; d = far(a, b); part = Math.min(1, rest / d); g.lineTo((a[0] + (b[0] - a[0]) * part) * outline.k - outline.box[0], (a[1] + (b[1] - a[1]) * part) * outline.k - outline.box[1]); rest -= d }
                g.lineWidth = j ? 2 : 8; g.strokeStyle = j ? "#FFA64D" : "rgba(255,166,77,0.20)"; g.stroke()
            } } }
}
