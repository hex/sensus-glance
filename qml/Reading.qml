// SPDX-License-Identifier: MIT
// Set each digit straight to the reported value. Only a changed digit settles into place.
import QtQuick 2.0

Item {
    id: reading
    property string text
    property int size: 42
    property bool lean: false
    property color color: look.low
    width: digits.width; height: sample.height
    baselineOffset: sample.baselineOffset
    Say { id: sample; visible: false; text: "0"; size: reading.size; lean: reading.lean; strong: true }
    Row {
        id: digits
        Repeater {
            model: reading.text.length
            Say {
                id: digit
                property bool ready: false
                Component.onCompleted: ready = true
                text: reading.text.charAt(index)
                size: reading.size; lean: reading.lean; strong: true; color: reading.color
                onTextChanged: {
                    settle.stop()
                    offset = 0
                    if (ready && visible && !car.wrong && /^[0-9]$/.test(digit.text)) settle.start()
                }
                property real offset: 0
                transform: Translate { y: digit.offset }
                opacity: 1 - offset * 0.055
                NumberAnimation { id: settle; target: digit; property: "offset"; from: 5; to: 0; duration: 165; easing.type: Easing.OutCubic }
            }
        }
    }
}
