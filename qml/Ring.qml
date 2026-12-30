// SPDX-License-Identifier: MIT
// A line of light on the ground around the back of the car. It comes out of the dark at both ends and has no edges there.
import QtQuick 2.0
import "Maths.js" as Maths

Item {
    id: ring
    property real value: 0                     // 0 to 1
    property bool known: true
    property int parts: 3
    property real rx: 300
    property real flat: 0.36
    property int thick: 8
    property string glow: look.now.glow
    property string core: look.now.core
    width: 748; height: 14 + rx * flat + 50
    onValueChanged: band.requestPaint()
    onKnownChanged: band.requestPaint()
    onGlowChanged: band.requestPaint()
    onRxChanged: band.requestPaint()
    Canvas {
        id: band
        anchors.fill: parent
        onPaint: {
            var g = getContext("2d"), from = Math.PI * 0.99, to = Math.PI * 0.01, now = from + (to - from) * ring.value, i, t
            g.reset(); g.clearRect(0, 0, width, height); g.translate(374, 14); g.scale(1, ring.flat); g.lineCap = "round"
            // Nothing at the height of the ends, all of it from a third of the way down.
            function fade(rgb, most) { var f = g.createLinearGradient(0, 0, 0, ring.rx * 0.62); f.addColorStop(0, "rgba(" + rgb + ",0)"); f.addColorStop(0.25, "rgba(" + rgb + "," + most * 0.22 + ")"); f.addColorStop(1, "rgba(" + rgb + "," + most + ")"); return f }
            function arc(a, b, w, ink) { g.lineWidth = w; g.strokeStyle = ink; g.beginPath(); g.arc(0, 0, ring.rx, a, b, true); g.stroke() }
            arc(from, to, ring.thick * 0.5, fade("255,255,255", 0.34))
            for (i = 1; i < ring.parts; i++) { t = from + (to - from) * i / ring.parts; g.lineWidth = 4; g.strokeStyle = "rgba(255,255,255,0.6)"; g.beginPath(); g.moveTo(Maths.cosine(t) * (ring.rx + 16), Maths.sine(t) * (ring.rx + 16)); g.lineTo(Maths.cosine(t) * (ring.rx + 30), Maths.sine(t) * (ring.rx + 30)); g.stroke() }
            if (ring.known && ring.value > 0.002) { for (i = ring.thick + 15; i > ring.thick; i -= 5) arc(from, now, i, fade(ring.glow, 0.055)); arc(from, now, ring.thick, fade(ring.core, 1)) }
        }
    }
    Picture {
        property real t: Math.PI * (0.99 - 0.98 * ring.value)
        width: 84; height: 54; source: "img/lamp.png"; visible: opacity > 0; opacity: ring.known ? 0.20 * Math.min(1, ring.value * 9) : 0
        x: 374 + Maths.cosine(t) * ring.rx - width / 2; y: 14 + Maths.sine(t) * ring.rx * ring.flat - height / 2
    }
}
