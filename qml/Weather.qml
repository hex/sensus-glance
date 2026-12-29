// SPDX-License-Identifier: MIT
// Rain and snow round the car: every drop has a place in the air in metres. The car drives into them, they fall, the wind carries them.
import QtQuick 2.0

Item {
    id: air
    property string kind: "clear"              // rain, snow, or clear
    property real metres: 0                    // driven
    property real seconds: 0
    property real pace: 0                      // metres in a second
    property bool front: false                 // between the camera and the car; else in front of the car and beside it
    property bool night: false
    property int many: front ? 14 : kind === "rain" ? 200 : 190
    property bool rain: kind === "rain"
    property real near: front ? 1.3 : 4.6
    property real deep: front ? 3.0 : 38       // the drops come again after this way
    property real fall: rain ? 8.0 : 1.1
    property real open: rain ? 0.030 : 0.016   // seconds of the shutter: the length of the trace
    property real thick: rain ? 0.0045 : 0.019
    property var seeds: { var a = [], i, s = front ? 77 : 11; function r() { s = (s * 16807) % 2147483647; return s / 2147483647 } for (i = 0; i < 200; i++) a.push([r(), r(), r(), r()]); return a }
    visible: kind !== "clear"
    anchors.fill: parent
    onSecondsChanged: place()
    function wrap(v, m) { v = v % m; return v < 0 ? v + m : v }
    function place() {
        if (!visible) return
        var wide = front ? 2.6 : 17, tall = front ? 3.0 : 7.5, wind = rain ? 1.4 : 0.8, i, n = Math.min(many, drops.count)
        for (i = 0; i < n; i++) {
            var q = drops.itemAt(i), c = seeds[i]; if (!q) continue
            var speed = fall * (0.8 + 0.4 * c[3]), gust = rain ? 0 : 0.35 * Math.sin(seconds * (0.7 + c[3]) + c[0] * 6.28)
            var ahead = near + wrap(c[2] * deep - metres, deep), h = tall - wrap(c[1] * tall + speed * seconds, tall), across = wrap(c[0] * wide + wind * seconds, wide) - wide / 2 + gust
            var ahead2 = ahead + pace * open, h2 = h + speed * open, across2 = across - wind * open
            var sx = 370 + 935 * across / ahead, sy = 277 + 935 * (1.8 - h) / ahead, dx = sx - (370 + 935 * across2 / ahead2), dy = sy - (277 + 935 * (1.8 - h2) / ahead2)
            var trail = Math.sqrt(dx * dx + dy * dy), own = 935 * thick * (0.6 + 0.8 * c[3]) / ahead, size = Math.max(rain ? 1.3 : 1.7, own)
            if (sx < -60 || sx > 810 || sy < -120 || sy > 960) { q.visible = false; continue }
            var a = Math.min(1, Math.pow(own / size, 0.7)) * Math.min(1, (near + deep - ahead) / (deep * 0.25)) * Math.min(1, h * 5) * Math.min(1, size * 5 / (size * 3 + trail * 0.35))
            if (night) { var beam = ahead - 8.6; a *= front ? 0.22 : beam < 0 ? 0.16 : 0.16 + 1.5 * Math.exp(-Math.pow(across / (0.55 * beam + 0.9), 2)) * Math.max(0, 1 - Math.max(0, h - 1.4) / (0.16 * beam + 1.2)) }
            q.visible = true; q.width = size * 3; q.height = trail + size * 3; q.x = sx - dx / 2 - q.width / 2; q.y = sy - dy / 2 - q.height / 2
            q.rotation = Math.atan2(dy, dx) * 180 / Math.PI - 90; q.opacity = Math.min(rain ? 0.62 : 0.95, a * (front ? rain ? 0.42 : 0.5 : rain ? 1.35 : 1.3))
        }
    }
    Repeater { id: drops; model: air.kind === "clear" ? 0 : air.many; Picture { source: "img/drop.png"; visible: false } }
}
