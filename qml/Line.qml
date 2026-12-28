// SPDX-License-Identifier: MIT
// A line of text, which may go on in a second one.
import QtQuick 2.0

Text {
    property string value
    text: value
    textFormat: Text.PlainText
    color: "#ffffff"
    font.pixelSize: 24
    wrapMode: Text.WordWrap
    maximumLineCount: 2
    elide: Text.ElideRight
}
