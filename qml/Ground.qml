// SPDX-License-Identifier: MIT
// The road as a plane that lies on the ground: what is drawn here is seen as the camera sees the road. The rotation gives the
// perspective; with these numbers its horizon is that of the pictures, 1 m along the road is 357.3 and 1 m across is 290.6.
import QtQuick 2.0

Item {
    id: ground
    property real paint: 1                     // how much of the line is seen
    property bool bright: true                 // by day
    property bool lamps: true
    property real wave: 0                      // the light that runs away from the car, 0 to 1
    property color tone: "white"
    width: 748; height: 935
    function row(metres) { return 800 + (3.218 - metres) * 357.3 }
    Item {
        width: 748; height: 935
        transform: Rotation { origin.x: 370; origin.y: 800; axis { x: 1; y: 0; z: 0 } angle: 62.95 }
        // A line along each edge of the asphalt. It thins out far away, where it is narrower than a point.
        Repeater { model: ground.paint > 0 ? 2 : 0
            Rectangle { x: 370 + (index ? 1 : -1) * 2.28 * 290.6 - 17; width: 34; y: ground.row(130); height: (130 - 1.7) * 357.3; opacity: (ground.bright ? 0.80 : 0.62) * ground.paint
                gradient: Gradient { GradientStop { position: 0; color: "#00C9CED4" } GradientStop { position: 0.60; color: "#B3C9CED4" } GradientStop { position: 0.84; color: ground.bright || ground.lamps ? "#FFC9CED4" : "#80C9CED4" } GradientStop { position: 0.965; color: ground.bright ? "#FFC9CED4" : "#70C9CED4" } GradientStop { position: 1; color: ground.bright ? "#FFC9CED4" : "#40C9CED4" } } } }
        Rectangle { property real from: 4.2 + 46 * ground.wave; visible: ground.wave > 0 && ground.wave < 1; x: 370 - 2.5 * 290.6; width: 5 * 290.6; y: ground.row(from + 4.5); height: 6 * 357.3; opacity: 0.9 * Math.min(1, ground.wave * 8) * (1 - ground.wave * 0.55)
            gradient: Gradient { GradientStop { position: 0; color: Qt.rgba(ground.tone.r, ground.tone.g, ground.tone.b, 0) } GradientStop { position: 0.22; color: Qt.rgba(ground.tone.r, ground.tone.g, ground.tone.b, 0.95) } GradientStop { position: 1; color: Qt.rgba(ground.tone.r, ground.tone.g, ground.tone.b, 0) } } }
    }
}
