// SPDX-License-Identifier: MIT
import QtQuick 2.0

Item {
    id: profile
    objectName: "vehicleProfile"
    width: 748; height: 856
    // data\profile keeps the places in these two lists: add at the end only, and raise MODELS and TRIMS in host/app.c.
    property var models: ["Unspecified", "XC40", "XC60", "XC90", "S60", "S90", "V60", "V60 Cross Country", "V90", "V90 Cross Country"]
    property var trims: ["Unspecified", "Momentum", "R-Design", "Inscription", "Polestar Engineered",
                         "R-Design Expression", "Inscription Expression", "Core", "Plus", "Ultimate"]
    property var labels: ["Model year", "Vehicle type", "Engine", "Propulsion", "Gearbox", "Head unit",
                          "Audio", "Steering", "Driver display", "Head-up display", "Telematics"]
    property var readings: [root.modelYear, root.vehicleType, root.engineCode, root.propulsionCode, root.gearboxCode,
                            root.unitCode, root.audioCode, root.steeringCode, root.instrumentCode, root.hudCode, root.telematicsCode]

    Say { x: 28; y: 116; size: 34; strong: true; color: "white"; text: "Vehicle profile" }
    Say { x: 720 - width; y: 125; size: 24; color: root.profileSaved && root.paintSaved ? look.lowSoft : look.lowWarn
        text: root.profileSaved && root.paintSaved ? "Manual choices" : "Not saved" }
    Repeater {
        model: ["Model", "Trim", "Paint"]
        Rectangle {
            id: row
            x: 28; y: 177 + index * 100; width: 692; height: 92; radius: 12; color: "#18232F"
            property var choices: index === 0 ? profile.models : index === 1 ? profile.trims : root.finishes
            property int selected: index === 0 ? root.modelIndex : index === 1 ? root.trimIndex : root.paintIndex
            function step(delta) {
                var next = (selected + delta + choices.length) % choices.length
                if (index === 0) root.wantsProfile(next, 0)
                else if (index === 1) root.wantsProfile(root.modelIndex, next)
                else root.wantsPaint(next)
            }
            Say { x: 20; anchors.verticalCenter: parent.verticalCenter; size: 25; text: modelData; color: look.lowSoft }
            SheetButton { x: 130; width: 92; height: 92; objectName: "prev" + modelData; label: "‹"; pixels: 42; onTapped: row.step(-1) }
            Say { x: 411 - width / 2; anchors.verticalCenter: parent.verticalCenter; size: 27; strong: true; color: "white"; text: row.choices[row.selected] }
            SheetButton { x: 600; width: 92; height: 92; objectName: "next" + modelData; label: "›"; pixels: 42; onTapped: row.step(1) }
        }
    }
    Say { x: 28; y: 478; size: 24; color: look.lowSoft; text: "Paint changes the XC40 image. Model and trim are labels." }
    Rectangle { x: 28; y: 534; width: 692; height: 1; color: "#354352" }
    Say { x: 28; y: 547; size: 26; strong: true; text: "Sensus codes"; color: "white" }
    Say { x: 235; y: 549; width: 485; size: 24; color: look.accent; horizontalAlignment: Text.AlignRight
        elide: Text.ElideRight; text: root.profileSays }
    Repeater {
        model: profile.labels
        Item {
            x: index < 6 ? 28 : 392; y: 596 + (index % 6) * 41; width: 328; height: 41
            Say { size: 24; color: look.lowSoft; text: modelData }
            Say { objectName: "profileValue" + index; x: parent.width - width; size: 24; strong: true; color: "white"
                text: root.number(profile.readings[index]) }
        }
    }
}
