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

    // The app's own. What the page tells the program is a signal named in host/page.def; what the program tells the page is a property.
    signal counted(int number)
    property int back: 0                    // what the program had kept, given back at the start
    onBackChanged: if (back > 0) count = back
    property int count: 0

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

        Text {
            id: number
            objectName: "number"
            anchors.horizontalCenter: parent.horizontalCenter
            y: root.full ? 120 : 20
            text: root.count
            color: "#ffffff"
            font.pixelSize: 144
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: number.bottom
            anchors.topMargin: 20
            spacing: 32
            Button {
                objectName: "more"
                width: 300; height: 110
                label: "Count"
                base: "#1f7f48"
                onTapped: { root.count += 1; root.counted(root.count) }
            }
            Button {
                objectName: "fullScreen"
                width: 300; height: 110
                visible: !root.full
                label: "Full screen"
                onTapped: root.wantsFullScreen()
            }
        }
    }
}
