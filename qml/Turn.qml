// SPDX-License-Identifier: MIT
// The two rear tyres. One sheet has sixteen pictures of a quarter turn, the left tyre above, the right one below; the other
// has four of a tread too fast for the eye.
import QtQuick 2.0

Item {
    id: turn
    property string light: "day"
    property real at: 0                        // 0 to 16
    property real blur: 0                      // 0: every block is seen, 1: only the grooves
    property real drop1: 0                     // how far the left tyre is below its place
    property real drop2: 0
    property real k: 748 / 1280
    Repeater { model: 2
        Item {
            id: tyre
            property int side: index
            clip: true
            x: (side ? 856 : 306) * turn.k; y: 1003 * turn.k + (side ? turn.drop2 : turn.drop1); width: 108 * turn.k; height: 156 * turn.k
            Repeater { model: 2
                Picture { property int nr: (Math.floor(turn.at) + index) % 16
                    visible: turn.blur < 1; source: "wheel/" + turn.light + ".png"; opacity: index ? turn.at - Math.floor(turn.at) : 1
                    width: 1728 * turn.k; height: 312 * turn.k; x: -nr * tyre.width; y: -tyre.side * tyre.height } }
            Picture { visible: turn.blur > 0; opacity: turn.blur; source: "wheel/" + turn.light + "-fast.png"
                width: 432 * turn.k; height: 312 * turn.k; x: -(Math.floor(turn.at / 4) % 4) * tyre.width; y: -tyre.side * tyre.height }
        }
    }
}
