// SPDX-License-Identifier: MIT
// In the empty middle of the page while still pictures are missing: how many are there, what holds the others up, and the other way to get them. A page that has
// no pictures for another reason, such as the memory, says nothing.
import QtQuick 2.0

Column {
    id: missing
    property bool taken: root.picturesTaken > 0
    property bool all: taken && !car.driving           // in the drive just what is read at a glance
    // before the first is asked for, and while one is asked for or on its way, nothing holds them up
    property string reason: ["Not asked yet", "The server answers", "Asked, nothing yet", "Asked again, nothing yet"].indexOf(root.packsSays) < 0 ? root.packsSays : ""
    visible: root.scenery === 0 && (!taken || root.stillsHave < root.stillsAll)
    x: 20; width: 708; spacing: 9                      // as wide as the rows of the sheet: the longest reason has 55 letters, and the unit's own typeface may be wider than a PC's

    Say { objectName: "missingTitle"; width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 32; text: !missing.taken ? "This unit takes no pictures" : missing.reason ? "Pictures are missing" : "Loading the pictures" }
    Say { objectName: "missingMuch"; visible: missing.taken; width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 27; color: look.soft; text: root.megabytes(root.stillsHave, root.stillsAll) }
    Rectangle {
        id: line
        objectName: "missingBar"
        property real part: root.stillsAll > 0 ? root.stillsHave / root.stillsAll : 0
        visible: missing.all
        anchors.horizontalCenter: parent.horizontalCenter
        width: 320; height: 6; radius: 3; color: "#26313C"
        Rectangle { width: line.width * line.part; height: 6; radius: 3; color: look.accent }
    }
    Say { objectName: "missingReason"; visible: missing.all && missing.reason !== ""; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; size: 24; color: look.soft; text: missing.reason }
    Say { objectName: "missingStick"; visible: missing.all; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; size: 24; color: look.soft; text: "Or copy the folder Glance-pictures to a USB stick" }
}
