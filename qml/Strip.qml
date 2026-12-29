// SPDX-License-Identifier: MIT
// One moving picture out of a sheet of thirty: the picture of now, and the next one coming through it.
// Plain pictures, because AnimatedSprite does not smooth what it enlarges. One pixel at each edge stays out of sight.
import QtQuick 2.0

Item {
    id: strip
    property string sheet
    property int across
    property int down
    property int wide
    property int high
    property real at: 0
    property int count: 30
    property bool clear: false                 // see-through pictures: the one goes as the other comes, or they would add up
    property real kx: width / (wide - 2)
    property real ky: height / (high - 2)
    clip: true
    Repeater { model: 2
        Picture {
            property int nr: (Math.floor(strip.at) + index) % strip.count
            property real part: strip.at - Math.floor(strip.at)
            source: strip.sheet; opacity: index ? part : strip.clear ? 1 - part : 1
            width: strip.across * strip.wide * strip.kx; height: strip.down * strip.high * strip.ky
            x: -(nr % strip.across * strip.wide + 1) * strip.kx; y: -(Math.floor(nr / strip.across) * strip.high + 1) * strip.ky
        }
    }
}
