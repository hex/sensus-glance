// SPDX-License-Identifier: MIT
// A name, and under it the value.
import QtQuick 2.0

Item {
    id: cell
    property string name
    property string value
    property int pixels: 44     // the size of the value
    property int lines: 1
    height: title.height + shown.height

    Text { id: title; text: cell.name; color: "#b8b8b8"; font.pixelSize: 24 }
    Text {
        id: shown
        y: title.height
        width: cell.width
        text: cell.value
        textFormat: Text.PlainText
        color: "#ffffff"
        font.pixelSize: cell.pixels
        wrapMode: Text.WordWrap
        maximumLineCount: cell.lines
        elide: Text.ElideRight
    }
}
