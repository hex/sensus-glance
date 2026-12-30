// SPDX-License-Identifier: MIT
// What the rear tyres throw up: water, powder, or the dust of a track. Both sides play the same pictures, far apart in time.
import QtQuick 2.0
import "Maths.js" as Maths

Item {
    id: spray
    property string kind: ""                   // wet, snow, dust, or nothing
    property real strength: 0.4
    property real run: 0                       // in pictures
    visible: kind !== "" && opacity > 0.01
    Repeater { model: spray.kind === "" ? 0 : 2
        Item {
            id: side
            property real at: Maths.rest(spray.run + index * 11, 24)
            clip: true; width: 240; height: 200; x: (index ? 526.5 : 217) - 120; y: 660 - 39
            transform: Scale { origin.x: 120; xScale: index ? 1 : -1 }
            Repeater { model: 2
                Picture { property int nr: (Math.floor(side.at) + index) % 24; property real part: side.at - Math.floor(side.at)
                    source: "img/wake-" + spray.kind + ".png"; width: 1440; height: 800; x: -(nr % 6) * 240; y: -Math.floor(nr / 6) * 200; opacity: spray.strength * (index ? part : 1 - part) } }
        }
    }
}
