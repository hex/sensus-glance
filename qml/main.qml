// SPDX-License-Identifier: MIT
// Car Data. The unit has Qt 5.1: QtQuick 2.0 and ES5 JavaScript only, no QtQuick.Controls.
// The window covers the whole screen and is see-through; the kit's host/tile.cpp says which part of it is ours.
import QtQuick 2.0

Item {
    id: root
    width: 768
    height: 1024

    // set by the host
    property int placeX: 0
    property int placeY: 0
    property int placeWidth: 0
    property int placeHeight: 0
    property int banner: 0                  // the height above the place where the unit takes the touches: room for a title
    property int full: 0
    signal wantsFullScreen()

    // to the program: host/page.def
    signal marked(string what)
    signal allShut()

    Rectangle {
        x: root.placeX; y: root.placeY - root.banner
        width: root.placeWidth; height: root.banner
        visible: root.banner > 0
        color: "#181818"
        Image { id: logo; x: 28; anchors.bottom: parent.bottom; anchors.bottomMargin: 14; source: "logo.png" }
        Text {
            anchors.left: logo.right; anchors.leftMargin: 20; anchors.verticalCenter: logo.verticalCenter
            text: "Car Data"; color: "#ffffff"; font.pixelSize: 44
        }
    }

    Rectangle {
        x: root.placeX; y: root.placeY
        width: root.placeWidth; height: root.placeHeight
        color: "#181818"
        clip: true

        Button {
            objectName: "fullScreen"
            anchors.right: parent.right; anchors.rightMargin: 20
            anchors.bottom: parent.bottom; anchors.bottomMargin: 20
            width: 300; height: 96
            visible: !root.full
            label: "Full screen"
            onTapped: root.wantsFullScreen()
        }
    }
}
