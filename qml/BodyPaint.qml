// SPDX-License-Identifier: MIT
// XC40 bodywork in the coordinates of the original artwork. Keep glass, trim and lamps clear.
import QtQuick 2.0

Canvas {
    id: finish
    property string panel
    property string scene
    property int opened: 0
    property real strength: 1
    property int choice: root.paintIndex
    visible: choice > 0 && choice < root.paints.length
    opacity: strength * (scene.indexOf("night") >= 0 ? 0.32 : scene === "dusk" ? 0.43 : scene.indexOf("snow") === 0 ? 0.49 : 0.70)
    onChoiceChanged: requestPaint()
    onOpenedChanged: requestPaint()
    onVisibleChanged: if (visible) requestPaint()
    onPaint: {
        var g = getContext("2d")
        g.reset()
        g.clearRect(0, 0, width, height)
        if (!visible) return
        g.fillStyle = root.paints[choice]
        function gloss(start, end) {
            var colour = root.paints[choice]
            var band = g.createLinearGradient(0, start, 0, end)
            band.addColorStop(0, colour)
            band.addColorStop(0.35, Qt.lighter(colour, 1.24))
            band.addColorStop(0.68, Qt.darker(colour, 1.35))
            band.addColorStop(1, colour)
            g.fillStyle = band
        }
        function shape(points) {
            g.beginPath()
            g.moveTo(points[0][0], points[0][1])
            for (var i = 1; i < points.length; i++) {
                var p = points[i]
                if (p.length === 2) g.lineTo(p[0], p[1])
                else g.quadraticCurveTo(p[0], p[1], p[2], p[3])
            }
            g.closePath()
            g.fill()
        }
        if (panel === "parked") {
            g.scale(width / 1280, height / 370)
            g.translate(0, -680)
            gloss(703, 1003)
            shape([[114,846],[150,801,270,784],[406,760,718,771],[720,784],[765,781],
                   [784,819,809,777],[1033,760],[1046,755,1083,695],[1123,695],[1174,760],[1196,779],
                   [1170,781],[1192,817],[1204,820],[1211,900],[1186,826,1121,863],
                   [1087,882,1071,948],[1052,951],[1027,977],[780,1005],[749,985],[735,985],
                   [728,874,649,872],[562,863,528,1009],[503,1014],[490,1031],[375,1038],[336,995],
                   [117,990],[102,1024],[106,978],[89,965],[90,930],[111,904],[121,860]])
            g.globalCompositeOperation = "destination-out"
            shape([[125,854],[335,854],[357,854,353,915],[331,945],[137,941],[126,925]])
            shape([[375,858],[559,836],[518,895],[398,904]])
            shape([[383,994],[403,982],[490,976],[497,1016],[415,1025]])
        } else if (panel === "rear") {
            g.scale(width / 720, height / 700)
            gloss(160, 436)
            shape([[154,258],[565,258],[567,300],[591,328],[658,320],[675,298],
                   [699,316,691,424],[668,430],[486,437],[475,416],[249,416],[235,437],
                   [43,429],[22,420],[13,343,39,297],[54,320],[129,328],[151,300]])
            shape([[57,253],[76,226,80,209],[108,182],[124,154],[141,155],[119,249],[61,261]])
            shape([[661,253],[644,226,635,205],[609,182],[591,154],[575,155],[599,249],[652,261]])
            // The moving car has soft edges, especially around the mirrors.
            var fade = g.createLinearGradient(0, 0, 720, 0)
            fade.addColorStop(0, "transparent")
            fade.addColorStop(0.10, "black")
            fade.addColorStop(0.90, "black")
            fade.addColorStop(1, "transparent")
            g.globalCompositeOperation = "destination-in"
            g.fillStyle = fade
            g.fillRect(0, 0, 720, 700)
        } else if (panel === "above") {
            g.scale(width / 540, height / 960)
            shape([[94,320],[94,170],[104,111,200,89],[333,89],[428,108,443,178],[446,320],
                   [420,320],[401,260,270,259],[142,259,120,320]])
            for (var side = 0; side < 2; side++) {
                g.save()
                if (side) { g.translate(540, 0); g.scale(-1, 1) }
                if (!(opened & (1 << side))) shape([[95,320],[116,324],[111,543],[94,543]])
                if (!(opened & (4 << side))) shape([[94,543],[111,543],[116,624],[134,695],[94,696]])
                else shape([[96,698],[119,645],[134,695],[94,715]])
                shape([[94,696],[134,695],[146,752],[133,809],[108,797],[102,756],[94,781]])
                g.restore()
            }
            shape([[154,834],[267,863,386,834],[386,850],[270,896,154,850]])
        } else if (panel === "lid") {
            g.scale(width / 540, height / 220)
            shape([[91,0],[136,0],[145,36],[134,89],[109,79],[103,39],[94,61]])
            shape([[449,0],[404,0],[395,36],[406,89],[431,79],[437,39],[446,61]])
            shape([[155,122],[268,134,385,122],[398,150],[392,185],[270,215,148,185],[142,151]])
        }
    }
}
