// SPDX-License-Identifier: MIT
// A brief parked-only locator. Low pressures always take precedence.
import QtQuick 2.0

Item {
    id: note
    property int corner: -1
    property bool known: corner >= 0 && car.tyres[corner].known
    property var spot: [[371,563], [124,598], [666,537], [466,576]][Math.max(0,corner)]
    function show(i) { corner = i; hold.restart(); reveal.restart() }
    // Cancel the display without changing the property that triggered the update.
    onKnownChanged: if (!known) { hold.stop(); reveal.stop() }
    visible: known && hold.running
    Timer { id: hold; interval: 3000 }
    SequentialAnimation { id: reveal
        NumberAnimation { target: note; property: "opacity"; from: 0; to: 1; duration: 140 }
        PauseAnimation { duration: 2590 }
        NumberAnimation { target: note; property: "opacity"; to: 0; duration: 220 }
    }
    Rectangle {
        x: note.spot[0] - 15; y: note.spot[1] - 15; width: 30; height: 30; radius: 15
        color: "#990B1826"; border.color: "#BFE8FF"; border.width: 3
    }
    Rectangle { x: note.spot[0] - 1; y: note.spot[1] + 15; width: 2; height: 657 - y; color: "#BFE8FF" }
    Rectangle { x: Math.max(32, Math.min(416, note.spot[0] - 150)); y: 656; width: 300; height: 62; radius: 12; color: "#EB102032"
        Say { anchors.centerIn: parent; size: 26; color: "white"; text: note.known ? car.corners[note.corner] + "   " + car.pressure(note.corner) + " bar" : "" }
    }
}
