// SPDX-License-Identifier: MIT
// Words or a number in the page's typeface.
import QtQuick 2.0

Text {
    property int size: 28
    property bool strong: false                // a title or a number
    property bool lean: false                  // the numbers of the Polestar look
    color: look.ink
    textFormat: Text.PlainText
    font.family: look.face(lean ? look.slant : strong ? look.strong : look.plain)
    font.weight: lean ? Font.DemiBold : strong && Font.Medium !== undefined ? Font.Medium : Font.Normal       // Qt 5.1 has no Medium: there the family's name says it
    font.italic: lean
    font.pixelSize: Math.round(size * 1.06)
}
