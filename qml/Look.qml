// SPDX-License-Identifier: MIT
// The colours and the typeface: from the look the driver chose and from the picture that is on the stage.
import QtQuick 2.0

QtObject {
    id: look

    property bool bright: stage.scene === "day" || stage.scene === "snowday"
    // Dark words need a pale sky behind them: not the plain ground, trees or rock, nor in the tile while driving, where they stand before bushes.
    property bool light: stage.lit && bright && (stage.kind === "parked" || stage.kind === "above" && stage.scene === "snowday"
        || stage.kind === "road" && root.full > 0 && (stage.mode === "comfort" || stage.mode === "offroad"))
    property var modes: ({
        comfort: { accent: "#BFE8FF", glow: "170,224,255", core: "244,252,255", cam: 1.02 },
        eco: { accent: "#A6F0BE", glow: "104,226,148", core: "228,255,237", cam: 1.0 },
        dynamic: { accent: "#FF5A52", glow: "255,44,36", core: "255,228,224", cam: 1.13 },
        offroad: { accent: "#F3E0BD", glow: "240,214,168", core: "255,246,228", cam: 1.04 } })
    property var now: modes[car.mode]
    property color accent: now.accent
    property color ground: "#0B0F14"           // what is there without a picture
    property color ink: light ? "#0C2032" : "#FFFFFF"
    property color soft: light ? "#33495C" : "#C9D5E0"
    property color low: "#FFFFFF"              // on the lower part of a picture, which is dark at any hour
    property color lowSoft: "#CDD6DE"
    property color warn: light ? "#A84300" : "#FFA44A"
    property color lowWarn: "#FFA44A"
    property color glass: light ? "#73FFFFFF" : "#2BFFFFFF"
    property color rim: light ? "#66FFFFFF" : "#33FFFFFF"
    property string mark: light ? "-l" : ""

    // Saira, from its files once pictures are allowed: nobody has seen this unit load a font from a file. Until then, and if it does not, the unit's own.
    property Text own: Text {}
    property bool allowed: root.scenery > 0
    property bool asked: false                 // they stay loaded: Qt complains about a FontLoader that is given nothing again
    onAllowedChanged: if (allowed) asked = true
    property FontLoader strong: FontLoader { source: look.asked ? "type/saira-500.ttf" : "" }
    property FontLoader plain: FontLoader { source: look.asked ? "type/saira-400.ttf" : "" }
    property FontLoader slant: FontLoader { source: look.asked ? "type/saira-i600.ttf" : "" }
    function face(font) { return allowed && font.status === FontLoader.Ready ? font.name : own.font.family }
}
