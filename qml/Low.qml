// SPDX-License-Identifier: MIT
// The parked car in the dark, with light on the wheel that has too little air.
import QtQuick 2.0

Item {
    id: dim
    property int corner: 0
    property bool sound: picture.status === Image.Ready
    property int shift: root.full ? 44 : 236                                // how far the picture is moved up
    property var spot: [[374, 605], [467, 597], [665, 584], [143, 584]][corner]
    property bool toEast: spot[0] < 450
    clip: true
    Picture { id: picture; y: -dim.shift; width: 748; height: 935; source: "img/low-" + dim.corner + ".png" }
    Vignette { anchors.fill: parent }
    Foot {}
    Pointer {
        shown: stage.up > 0.5; corner: dim.corner
        spotX: dim.spot[0]; spotY: dim.spot[1] - dim.shift + (root.full ? 14 : -10)
        bendX: spotX + (dim.toEast ? 70 : -70); bendY: spotY + (root.full ? 96 : -58); endX: bendX + (dim.toEast ? 190 : -190)
        note: root.full ? "" : car.others
    }
}
