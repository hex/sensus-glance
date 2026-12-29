// SPDX-License-Identifier: MIT
// The diagnostics on the tile itself: what the parked session needs, without the full screen.
import QtQuick 2.0

Rectangle {
    id: sheet
    objectName: "tileSheet"
    property bool shown: false
    visible: shown
    width: 748; height: 576
    color: look.ground
    MouseArea { anchors.fill: parent; onPressed: root.felt("tileSheet pressed") }

    // Down to 179 the unit takes the touches: only lines to read are there
    Column {
        x: 20; y: 6
        Repeater { model: [["Live values", "Live"], ["Doors, windows", "More"], ["Tyres, fuel", "Settings"], ["Position", "Position"], ["Engine", "Gateway"], ["Weather", "Weather"]]
            Item {
                width: 708; height: 29
                Text { text: modelData[0]; color: "#b8b8b8"; font.pixelSize: 24 }
                Line { objectName: "tile" + modelData[1]; x: 200; width: 508; maximumLineCount: 1; value: root[modelData[1].toLowerCase() + "Says"] }
            }
        }
    }
    SheetButton { objectName: "tileAllShut"; x: 20; y: 190; width: 230; height: 90; label: "All is shut now"; base: "#1f7f48"; onTapped: root.allShut() }
    SheetButton { objectName: "tileAskGateway"; x: 262; y: 190; width: 204; height: 90; label: "Ask the engine"; base: "#1f487f"; onTapped: root.askGateway() }
    Knob { objectName: "closeTileSheet"; x: 636; y: 189; icon: "close"; pale: false; onTapped: sheet.shown = false }
    Line { objectName: "tileShut"; x: 20; y: 312; width: 708; maximumLineCount: 1; value: root.shutSays }
    Line { objectName: "tileMark"; x: 20; y: 362; width: 708; maximumLineCount: 1; font.pixelSize: 28; value: root.markSays }
    Row {
        x: 20; y: 466; spacing: 6
        Repeater { model: ["Door", "Window", "Tailgate", "Gear", "Lights", "Other"]
            SheetButton { objectName: "tileMark" + modelData; width: 113; height: 90; label: modelData; onTapped: root.marked(label) }
        }
    }
}
