// SPDX-License-Identifier: MIT
// Vehicle details. The diagnostic controls remain available even before pictures are allowed.
import QtQuick 2.0

Rectangle {
    id: sheet
    objectName: "sheet"
    property bool shown: false
    property bool rich: root.scenery > 0
    property int tab: 0
    property real away: shown ? 0 : 1
    Behavior on away { NumberAnimation { duration: sheet.shown ? 310 : 235; easing.type: Easing.OutCubic } }
    // Diagnostics is all there is until the pictures come: it stays in front when they do, and as long as the parked session is on.
    onShownChanged: if (shown) tab = !rich || root.partsState === 1 || guide.step > 0 ? 2 : 0
    onTabChanged: if (shown) arrive.restart()
    width: 748; height: 856
    y: height * away; visible: away < 1
    color: look.ground
    MouseArea { anchors.fill: parent; onPressed: root.felt("sheet pressed") }

    // One header stays put when switching tabs.
    Item {
        visible: sheet.rich
        width: 630; height: 100
        Repeater { model: ["Overview", "Appearance", "Diagnostics", "Profile"]
            Item {
                x: 8 + index * 156; width: 156; height: 98
                objectName: "tab" + modelData
                Say { id: caption; anchors.centerIn: parent; text: modelData; size: 24; strong: sheet.tab === index; color: sheet.tab === index ? "#FFFFFF" : "#ADBDCC" }
                Press { artwork: caption; onClicked: sheet.tab = index }
            }
        }
        Rectangle { x: 28; y: 96; width: 692; height: 1; color: "#354352" }
        Rectangle { x: 18 + sheet.tab * 156; y: 94; width: 136; height: 3; color: look.accent
            Behavior on x { NumberAnimation { duration: 210; easing.type: Easing.OutCubic } } }
    }
    Line { objectName: "fullBefore"; visible: !sheet.rich && !guide.step; x: 20; y: 4; width: 600; value: root.beforeSays }
    Knob { objectName: "closeSheet"; x: 636; y: 4; icon: "close"; pale: false; onTapped: sheet.shown = false }
    Item {
        id: body
        width: 748; height: 856
        NumberAnimation { id: arrive; target: body; property: "opacity"; from: 0.6; to: 1; duration: 175 }
        Loader { active: sheet.visible && root.placeWidth > 0 && sheet.rich && sheet.tab === 3; source: "Profile.qml" }
        Overview { visible: sheet.rich && sheet.tab === 0 }
        Loader { active: sheet.visible && root.placeWidth > 0 && sheet.rich && sheet.tab === 1; source: "Appearance.qml" }
        Item {
            visible: !sheet.rich || sheet.tab === 2
            Column {
                visible: guide.step < 2
                x: 20; y: 100
                Item { width: 708; height: 27; Text { text: "Live values"; color: "#b8b8b8"; font.pixelSize: 24 } Line { objectName: "fullLive"; x: 200; width: 508; maximumLineCount: 1; value: root.liveSays } }
                Item { width: 708; height: 27; Text { text: "Doors, windows"; color: "#b8b8b8"; font.pixelSize: 24 } Line { objectName: "fullMore"; x: 200; width: 508; maximumLineCount: 1; value: root.moreSays } }
                Item { width: 708; height: 27; Text { text: "Tyres, fuel"; color: "#b8b8b8"; font.pixelSize: 24 } Line { objectName: "fullSettings"; x: 200; width: 508; maximumLineCount: 1; value: root.settingsSays } }
                Item { width: 708; height: 27; Text { text: "Position"; color: "#b8b8b8"; font.pixelSize: 24 } Line { objectName: "fullPosition"; x: 200; width: 508; maximumLineCount: 1; value: root.positionSays } }
                Item { width: 708; height: 27; Text { text: "Speed"; color: "#b8b8b8"; font.pixelSize: 24 } Line { objectName: "fullMotion"; x: 200; width: 508; maximumLineCount: 1; value: root.motionSays } }
                Item { width: 708; height: 27; Text { text: "Weather"; color: "#b8b8b8"; font.pixelSize: 24 } Line { objectName: "fullWeather"; x: 200; width: 508; maximumLineCount: 1; value: root.weatherSays } }
                Item { width: 708; height: 54; Text { text: "Pictures"; color: "#b8b8b8"; font.pixelSize: 24 } Line { objectName: "fullPictures"; x: 200; width: 508; value: root.megabytes(root.picturesHave, root.picturesAll) + (root.packsSays ? ". " + root.packsSays : "") } }
            }
            Row {
                visible: guide.step < 2
                x: 20; y: 318
                Value { objectName: "fullTyre1"; width: 125; name: "Tyre 1, bar"; pixels: 38; value: root.bar(root.tyre1) }
                Value { objectName: "fullRaw1"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw1) }
                Value { objectName: "fullTyre2"; width: 125; name: "Tyre 2, bar"; pixels: 38; value: root.bar(root.tyre2) }
                Value { objectName: "fullRaw2"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw2) }
                Value { objectName: "fullTyre3"; width: 125; name: "Tyre 3, bar"; pixels: 38; value: root.bar(root.tyre3) }
                Value { objectName: "fullRaw3"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw3) }
                Value { objectName: "fullTyre4"; width: 125; name: "Tyre 4, bar"; pixels: 38; value: root.bar(root.tyre4) }
                Value { objectName: "fullRaw4"; width: 52; name: "raw"; pixels: 24; value: root.number(root.tyreRaw4) }
            }
            Value { objectName: "fullRange"; x: 20; y: 392; width: 120; name: "Range"; pixels: 38; value: root.number(root.range) }
            Value { objectName: "fullSpeed"; x: 140; y: 392; width: 160; name: "Speed, km/h"; pixels: 38; value: root.number(root.speed) }
            Value {
                objectName: "fullOpen"
                x: 300; y: 392; width: 428
                name: "Open"; pixels: 24; lines: 2
                value: root.openParts(root.partsState, root.partsOpen, guide.step === 0 || guide.step === 2 ? "First tap All is shut now, when all is shut" : "Nothing is kept as shut yet")
            }
            Column {
                x: 20; y: 474
                Line { objectName: "fullLiveRaw"; width: 708; value: root.liveRaw }
                Line { objectName: "fullMoreRaw"; width: 708; maximumLineCount: 1; value: root.moreRaw }
            }
            SheetButton {
                objectName: "allShut"
                visible: guide.step === 0 || guide.step === 2       // a tap while a door is open would keep that as shut
                x: 20; y: 556
                width: 230; height: 90
                label: "All is shut now"
                base: "#1f7f48"
                onTapped: root.allShut()
            }
            Line { objectName: "fullShut"; visible: guide.step !== 1; x: 266; y: 556; width: 462; maximumLineCount: 1; value: root.shutSays }
            Line { objectName: "fullMark"; visible: guide.step !== 1; x: 266; y: 606; width: 462; maximumLineCount: 1; font.pixelSize: 28; value: root.markSays }
            Row {
                visible: guide.step !== 1
                x: 20; y: 654
                spacing: 6
                SheetButton { objectName: "markDoor"; width: 113; height: 90; pixels: 24; label: "Door"; base: guide.base(label); onTapped: root.marked(label) }
                SheetButton { objectName: "markWindow"; width: 113; height: 90; pixels: 24; label: "Window"; base: guide.base(label); onTapped: root.marked(label) }
                SheetButton { objectName: "markTailgate"; width: 113; height: 90; pixels: 24; label: "Tailgate"; base: guide.base(label); onTapped: root.marked(label) }
                SheetButton { objectName: "markGear"; width: 113; height: 90; pixels: 24; label: "Gear"; base: guide.base(label); onTapped: root.marked(label) }
                SheetButton { objectName: "markLights"; width: 113; height: 90; pixels: 24; label: "Lights"; base: guide.base(label); onTapped: root.marked(label) }
                SheetButton { objectName: "markOther"; width: 113; height: 90; pixels: 24; label: "Other"; base: guide.base(label); onTapped: root.marked(label) }
            }
            Row {
                visible: guide.step !== 1
                x: 20; y: 752
                spacing: 6
                Line { objectName: "before"; visible: sheet.rich || guide.step > 0; width: guide.step ? 708 : 520; maximumLineCount: guide.step ? 3 : 4; value: root.beforeSays }
                SheetButton { visible: sheet.rich && !guide.step; objectName: "whatToDo"; width: 182; height: 90; label: "What to do"; base: "#1f7f48"; onTapped: guide.step = 1 }
                SheetButton { visible: !sheet.rich && !guide.step; objectName: "lookComfort"; width: 172; height: 90; pixels: 24; label: "Comfort"; base: root.mode === "comfort" ? "#7a6a3a" : "#404040"; onTapped: root.wantsLook("comfort") }
                SheetButton { visible: !sheet.rich && !guide.step; objectName: "lookEco"; width: 172; height: 90; pixels: 24; label: "Eco"; base: root.mode === "eco" ? "#7a6a3a" : "#404040"; onTapped: root.wantsLook("eco") }
                SheetButton { visible: !sheet.rich && !guide.step; objectName: "lookDynamic"; width: 172; height: 90; pixels: 24; label: "Polestar"; base: root.mode === "dynamic" ? "#7a6a3a" : "#404040"; onTapped: root.wantsLook("dynamic") }
                SheetButton { visible: !sheet.rich && !guide.step; objectName: "lookOffroad"; width: 172; height: 90; pixels: 24; label: "Off Road"; base: root.mode === "offroad" ? "#7a6a3a" : "#404040"; onTapped: root.wantsLook("offroad") }
            }
            Guide { id: guide; x: 20; y: step === 1 ? 560 : 100 }
        }
    }
}
