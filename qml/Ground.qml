// SPDX-License-Identifier: MIT
// What lies on the road: a white line along each edge of the asphalt, and at the start a light that runs away from the car.
// The pictures are drawn as the camera sees the ground: 1683 / metres points below the horizon, which is at 277.
import QtQuick 2.0

Item {
    id: ground
    property string mode
    property bool painted: true                // the road has lines, and they can be seen
    property bool bright: true                 // by day
    property real beam: 1                      // how much light the lamps give
    property real wave: 0                      // the light that runs away from the car, 0 to 1
    width: 748; height: 935
    Repeater { model: ground.painted ? 2 : 0
        Picture {
            x: index ? 370 : 370 - width; y: 290; width: 378; height: 298; mirror: index === 0; opacity: ground.bright ? 0.80 : 0.62 * (0.5 + 0.5 * ground.beam)
            source: "img/edges-" + (ground.bright ? "day" : "dark") + ".png"
        }
    }
    // The picture is that of 3 to 6 m. Further away it is the same, smaller.
    Picture {
        id: ahead
        property real nearer: 3 / (3 + 46 * ground.wave)
        x: 370 - width / 2; y: 277 + 280.5; width: 1558.33; height: 280.5; visible: ground.wave > 0 && ground.wave < 1; opacity: 0.9 * Math.min(1, ground.wave * 8) * (1 - ground.wave * 0.55)
        transform: Scale { origin.x: 779.17; origin.y: -280.5; xScale: ahead.nearer; yScale: ahead.nearer }
        source: ground.wave < 1 ? "img/ahead-" + ground.mode + ".png" : ""
    }
}
