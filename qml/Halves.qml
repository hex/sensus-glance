// SPDX-License-Identifier: MIT
// One picture of a loop whose sheet is in two halves, NAME0.bmp and NAME1.bmp. Both stay loaded: a loop goes through them again and again.
// One pixel at each edge of the picture lies outside, for whatever clips this.
import QtQuick 2.0

Item {
    id: halves
    property string sheet                      // NAME
    property int nr                            // which picture of the loop
    property int across
    property int down                          // rows in each half
    property int wide
    property int high
    property real kx                           // points on the page for one of the sheet
    property real ky
    Repeater { model: 2
        Picture {
            visible: Math.floor(halves.nr / (halves.across * halves.down)) === index
            source: halves.sheet ? halves.sheet + index + ".bmp" : ""
            width: halves.across * halves.wide * halves.kx; height: halves.down * halves.high * halves.ky
            x: -(halves.nr % halves.across * halves.wide + 1) * halves.kx; y: -(Math.floor(halves.nr % (halves.across * halves.down) / halves.across) * halves.high + 1) * halves.ky
        }
    }
}
