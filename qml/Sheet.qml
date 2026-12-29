// SPDX-License-Identifier: MIT
// The numbers as the car gives them, the state of each source, the marks for the log, and the choice of the look. It comes up over the full screen.
// It keeps the unit's own typeface: this page has to be right even when nothing else is.
import QtQuick 2.0

Rectangle {
    id: sheet
    property bool shown: false
    property real away: shown ? 0 : 1
    Behavior on away { NumberAnimation { duration: 340; easing.type: Easing.OutCubic } }
    objectName: "sheet"
    width: 748; height: 856
    y: height * away; visible: away < 1
    color: look.ground
    MouseArea { anchors.fill: parent }          // nothing behind it is tapped

    Line { objectName: "fullBefore"; x: 20; y: 4; width: 600; value: root.beforeSays }
    Knob { objectName: "closeSheet"; x: 636; y: 6; icon: "close"; pale: false; onTapped: sheet.shown = false }
    Grid {
        x: 20; y: 70
        columns: 2; columnSpacing: 20
        Text { text: "Live values"; color: "#b8b8b8"; font.pixelSize: 24 }
        Line { objectName: "fullLive"; width: 500; maximumLineCount: 1; value: root.liveSays }
        Text { text: "Doors, windows"; color: "#b8b8b8"; font.pixelSize: 24 }
        Line { objectName: "fullMore"; width: 500; maximumLineCount: 1; value: root.moreSays }
        Text { text: "Tyres, fuel"; color: "#b8b8b8"; font.pixelSize: 24 }
        Line { objectName: "fullSettings"; width: 500; maximumLineCount: 1; value: root.settingsSays }
        Text { text: "Position"; color: "#b8b8b8"; font.pixelSize: 24 }
        Line { objectName: "fullPosition"; width: 500; maximumLineCount: 1; value: root.positionSays }
        Text { text: "Engine"; color: "#b8b8b8"; font.pixelSize: 24 }
        Line { objectName: "fullGateway"; width: 500; maximumLineCount: 1; value: root.gatewaySays }
        Text { text: "Weather"; color: "#b8b8b8"; font.pixelSize: 24 }
        Line { objectName: "fullWeather"; width: 500; maximumLineCount: 1; value: root.weatherSays }
    }
    Row {
        x: 20; y: 268
        Value { objectName: "fullTyre1"; width: 125; name: "Tyre 1, bar"; value: root.bar(root.tyre1) }
        Value { objectName: "fullRaw1"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw1) }
        Value { objectName: "fullTyre2"; width: 125; name: "Tyre 2, bar"; value: root.bar(root.tyre2) }
        Value { objectName: "fullRaw2"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw2) }
        Value { objectName: "fullTyre3"; width: 125; name: "Tyre 3, bar"; value: root.bar(root.tyre3) }
        Value { objectName: "fullRaw3"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw3) }
        Value { objectName: "fullTyre4"; width: 125; name: "Tyre 4, bar"; value: root.bar(root.tyre4) }
        Value { objectName: "fullRaw4"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw4) }
    }
    Value { objectName: "fullRange"; x: 20; y: 358; width: 120; name: "Range"; value: root.number(root.range) }
    Value { objectName: "fullSpeed"; x: 140; y: 358; width: 160; name: "Speed, km/h"; value: root.number(root.speed) }
    Value {
        objectName: "fullOpen"
        x: 300; y: 358; width: 428
        name: "Open"; pixels: 24; lines: 2
        value: root.openParts(root.partsState, root.partsOpen, "First tap All is shut now, when all is shut")
    }
    Column {
        x: 20; y: 453
        Line { objectName: "fullLiveRaw"; width: 708; value: root.liveRaw }
        Line { objectName: "fullMoreRaw"; width: 708; maximumLineCount: 1; value: root.moreRaw }
    }
    Button {
        objectName: "allShut"
        x: 20; y: 556
        width: 230; height: 90
        label: "All is shut now"
        base: "#1f7f48"
        onTapped: root.allShut()
    }
    Line { objectName: "fullShut"; x: 266; y: 556; width: 462; maximumLineCount: 1; value: root.shutSays }
    Line { objectName: "fullMark"; x: 266; y: 606; width: 462; maximumLineCount: 1; font.pixelSize: 28; value: root.markSays }
    Row {
        x: 20; y: 654
        spacing: 6
        Button { objectName: "markDoor"; width: 113; height: 90; pixels: 24; label: "Door"; onTapped: root.marked(label) }
        Button { objectName: "markWindow"; width: 113; height: 90; pixels: 24; label: "Window"; onTapped: root.marked(label) }
        Button { objectName: "markTailgate"; width: 113; height: 90; pixels: 24; label: "Tailgate"; onTapped: root.marked(label) }
        Button { objectName: "markGear"; width: 113; height: 90; pixels: 24; label: "Gear"; onTapped: root.marked(label) }
        Button { objectName: "markLights"; width: 113; height: 90; pixels: 24; label: "Lights"; onTapped: root.marked(label) }
        Button { objectName: "markOther"; width: 113; height: 90; pixels: 24; label: "Other"; onTapped: root.marked(label) }
    }
    Row {
        x: 20; y: 752
        spacing: 6
        Button { objectName: "askGateway"; width: 204; height: 90; label: "Ask the engine"; base: "#1f487f"; onTapped: root.askGateway() }
        Button { objectName: "lookComfort"; width: 120; height: 90; pixels: 24; label: "Comfort"; base: root.mode === "comfort" ? "#7a6a3a" : "#404040"; onTapped: root.wantsLook("comfort") }
        Button { objectName: "lookEco"; width: 120; height: 90; pixels: 24; label: "Eco"; base: root.mode === "eco" ? "#7a6a3a" : "#404040"; onTapped: root.wantsLook("eco") }
        Button { objectName: "lookDynamic"; width: 120; height: 90; pixels: 24; label: "Polestar"; base: root.mode === "dynamic" ? "#7a6a3a" : "#404040"; onTapped: root.wantsLook("dynamic") }
        Button { objectName: "lookOffroad"; width: 120; height: 90; pixels: 24; label: "Off Road"; base: root.mode === "offroad" ? "#7a6a3a" : "#404040"; onTapped: root.wantsLook("offroad") }
    }
}
