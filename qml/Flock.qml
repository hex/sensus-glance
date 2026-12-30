// SPDX-License-Identifier: MIT
// Eleven birds in a loose line, far away: they cross the sky in 17 s and are gone.
import QtQuick 2.0
import "Maths.js" as Maths

Item {
    id: flock
    property real way: 0
    property bool flies: fly.running
    function pass() { fly.restart() }
    NumberAnimation { id: fly; target: flock; property: "way"; from: 0; to: 1; duration: 17000 }
    Repeater { model: flock.flies ? [[0, 0, 0], [17, 9, 3], [21, -6, 5], [35, 16, 1], [40, -9, 6], [52, 22, 4], [60, -15, 2], [69, 31, 7], [83, -17, 0], [88, 38, 3], [104, -24, 5]] : []
        Item {
            id: bird
            property real t: flock.way * 17
            property real big: 17 - 7 * flock.way                          // they fly away from us
            property bool glides: Maths.sine(t * 0.8 + index * 2.3) > 0.55
            x: 790 - 900 * flock.way + modelData[0] * big / 13 + 3 * Maths.sine(t * 0.9 + index); y: 176 - 64 * Maths.sine(flock.way * 2.1) + modelData[1] * big / 17 + 2 * Maths.sine(t * 1.3 + index * 1.7)
            width: big; height: big; clip: true
            Picture { width: bird.big * 8; height: bird.big; x: -(bird.glides ? 1 : Math.floor(bird.t * 26 + modelData[2]) % 8) * bird.big; source: "sky/bird.png"; opacity: 0.86 }
        }
    }
}
