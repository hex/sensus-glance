// SPDX-License-Identifier: MIT
// A rectangle out of one of the big pictures of the car from above.
import QtQuick 2.0

Item {
    id: piece
    property var box: [0, 0, 0, 0]
    property string source
    x: box[0]; y: box[1]; width: box[2]; height: box[3]; clip: true
    Picture { x: -piece.box[0]; y: -piece.box[1]; width: 540; height: 960; source: "img/above/" + piece.source + ".png" }
}
