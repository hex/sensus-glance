// SPDX-License-Identifier: MIT
// The car from above, for what stands open: each door swings on its hinge, the lid rises, open windows and the open roof show the
// inside. The front points to the left, as in the picture of the parked car.
import QtQuick 2.0
import "Maths.js" as Maths

Item {
    id: above
    property string scene
    property bool sound: floor.status === Image.Ready
    property bool live: stage.up > 0.3                   // seen: now the doors swing open
    property real cars: root.full ? 0.82 : 0.66          // the size of the car; its pictures are 540 by 960
    property real midX: live && car.isOpen(4) ? 360 : 374
    Behavior on midX { NumberAnimation { duration: 900; easing.type: Easing.InOutCubic } }
    property real midY: root.full ? 428 : 292
    property bool night: scene.indexOf("night") >= 0
    property bool dark: night || scene === "dusk"
    property bool white: scene.indexOf("snow") === 0
    property bool wet: scene.indexOf("rain") === 0
    // Match the parked car's nose and centre across the loader's short fade.
    property real rise: 1
    property real approach: stage.wanted.indexOf("parked ") === 0 ? 1 - stage.up : 1 - rise
    clip: true
    onLiveChanged: if (live && stage.before === "parked") up.restart()
    NumberAnimation { id: up; target: above; property: "rise"; from: 0; to: 1; duration: 840; easing.type: Easing.OutCubic }
    function swing(i) { return doors.count > i && doors.itemAt(i) ? doors.itemAt(i).swing : 0 }
    function ajar(i) { return swing(i) > 0.05 }
    property real cabinLight: Math.max(swing(0), swing(1), swing(2), swing(3), lid.raised)
    property real lamps: car.lamps ? 1 : 0
    Behavior on lamps { NumberAnimation { duration: 350 } }
    property real seconds: 0
    NumberAnimation on seconds { from: 0; to: 3600; duration: 3600000; loops: Animation.Infinite; running: above.white || above.wet }
    function windowOpen(part) { return live && car.isOpen(part) && (part === 9 || !car.isOpen(part - 5)) }        // that of an open door goes with it

    Item {
        anchors.fill: parent
        transform: [
            Rotation { origin.x: above.midX; origin.y: above.midY; angle: -3 * above.approach },
            Scale { origin.x: above.midX; origin.y: above.midY; xScale: 1 + (root.full ? 0.045 : 0.30) * above.approach; yScale: xScale },
            Translate { y: (root.full ? 36 : -8) * above.approach }
        ]
        Picture { id: floor; x: -120; y: -160; width: 990; height: 1238; source: "img/above/" + (above.white ? "snow" : "floor") + ".png" }
        // A little of the dry aggregate still shows through the water.
        Picture { anchors.fill: floor; source: above.wet ? "img/above/wet.png" : ""; opacity: 0.92 }
        // Rain lands on the ground, under the car and its shadows.
        Repeater { model: above.wet ? 22 : 0
            Picture {
                property real seed: Maths.rest(index * 0.618034, 1)
                property real run: above.seconds / (0.65 + 0.48 * seed) + Maths.rest(index * 0.38197, 1)
                property int turn: Math.floor(run)
                property real part: run - turn
                source: "img/above/ripple.png"
                width: (8 + 24 * part) * (0.7 + 0.5 * seed); height: width
                x: (index * 131 + turn * 277) % 748 - width / 2
                y: 120 + Maths.rest(index * 211 + turn * 389, above.height - 230) - height / 2
                rotation: index * 137 + turn * 53
                opacity: Math.min(1, part * 8) * (1 - part)
            }
        }
        Item {
            id: body
            width: 540; height: 960; x: above.midX - 270; y: above.midY - 482; rotation: -90; scale: above.cars
            // Reflections fall behind the body so the tyres and door shadows cut into them.
            Repeater { model: 2
                Picture { x: index ? 301 : 39; y: 799; width: 200; height: 180; source: "img/above/red.png"
                    opacity: above.lamps * (above.wet ? 1 : above.dark ? 0.68 : 0.14); visible: opacity > 0 }
            }
            Picture { x: -66; y: -54; width: 660; height: 1080; source: "img/above/shade.png" }
            Repeater { model: 4
                Picture {
                    property real amount: above.swing(index)
                    x: index % 2 ? 326 + 105 * amount : 14 - 105 * amount
                    y: (index > 1 ? 526 : 330) + 19 * amount
                    width: 200; height: 240; mirror: index % 2 === 1; source: "img/above/puddle.png"
                    opacity: amount * (above.dark ? 1 : above.wet ? 0.48 : 0.12); visible: opacity > 0
                }
            }
            Repeater { model: 4; Leaf { nr: index; part: "leafshade"; swing: above.swing(index) } }
            // One sill runs under both doors, even when only one swings out.
            Repeater { model: 2
                Picture { x: index ? 414 : 88; y: 310; width: 40; height: 420; mirror: index === 1; source: "img/above/sill.png" }
            }
            // The body in pieces, so that each door strip can give way to the open doorway.
            Repeater { model: [[0, 0, 540, 320], [0, 720, 540, 240], [165, 320, 210, 400]]; Piece { box: modelData; source: "shut" } }
            Repeater { model: 4
                Item {
                    property var box: [index % 2 ? 375 : 0, index > 1 ? 543 : 320, 165, index > 1 ? 177 : 223]
                    property bool bare: above.ajar(index)
                    Piece { box: parent.box; source: "bare"; visible: parent.bare }
                    Piece { box: parent.box; source: "shut"; visible: !parent.bare }
                }
            }
            BodyPaint {
                panel: "above"; width: 540; height: 960
                opened: (above.ajar(0) ? 1 : 0) | (above.ajar(1) ? 2 : 0) | (above.ajar(2) ? 4 : 0) | (above.ajar(3) ? 8 : 0)
            }
            // The open roof picture covers the rain on the sliding pane.
            Picture { x: 105; y: 110; width: 330; height: 540; source: above.wet ? "img/above/beads.png" : "" }
            Picture { x: 105; y: 250; width: 330; height: 175; source: above.white ? "img/above/wipers.png" : "" }
            Repeater { model: [[5, 110, 322, 45, 186], [6, 387, 322, 44, 186], [7, 110, 515, 45, 188], [8, 387, 515, 44, 188], [9, 171, 418, 198, 244]]
                Picture { x: modelData[1]; y: modelData[2]; width: modelData[3]; height: modelData[4]; source: "img/above/air-" + modelData[0] + ".png"; visible: opacity > 0
                    opacity: above.windowOpen(modelData[0]) ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 500 } } } }
            Picture {
                id: lid
                property real raised: above.live && car.isOpen(4) ? 1 : 0
                Behavior on raised { NumberAnimation { duration: 900; easing.type: Easing.InOutCubic } }
                BodyPaint { panel: "lid"; anchors.fill: parent }
                y: 720; width: 540; height: 220; source: "img/above/lid.png"
                opacity: Math.min(1, raised * 4); visible: opacity > 0; transform: Scale { yScale: 0.84 + 0.16 * lid.raised }
            }
            Repeater { id: doors; model: 4; Leaf { nr: index; swing: above.live && car.isOpen(index) ? 1 : 0
                Behavior on swing { NumberAnimation { duration: 860; easing.type: Easing.InOutCubic } } } }
        }
        Rectangle { x: -120; y: -160; width: 990; height: 1238; color: above.night ? above.white ? "#8C0A1836" : "#99040A18" : above.dark ? "#6E0A1630" : above.wet ? "#4D1C2630" : "#00000000" }
        Picture { width: 420 * above.cars; height: 300 * above.cars; x: above.midX - (400 + 405) * above.cars; y: above.midY - height / 2; source: "img/above/beam.png"; opacity: above.lamps * (above.dark ? 0.76 : 0.10) }
        // What stands open has an amber edge, which the light of the hour leaves alone.
        Item {
            width: 540; height: 960; x: body.x; y: body.y; rotation: -90; scale: above.cars
            // Courtesy lights stay warm under the blue night tint.
            Picture { x: 175; y: 432; width: 190; height: 224; source: "img/above/cabin.png"
                opacity: above.cabinLight * (above.dark ? 0.66 : 0.14) * (above.windowOpen(9) ? 1 : 0.53); visible: opacity > 0 }
            Repeater { model: 4
                Picture { x: index % 2 ? 378 : 110; y: index > 1 ? 538 : 346; width: 52; height: 180
                    mirror: index % 2 === 1; source: "img/above/jamb.png"
                    opacity: above.swing(index) * (above.dark ? 0.63 : 0.16); visible: opacity > 0 }
            }
            Repeater { model: 4; Leaf { nr: index; part: "leafline"; swing: above.swing(index) } }
            Repeater { model: [[5, [[231,655],[246,655],[299,830],[299,1006],[231,992]]], [6, [[852,655],[837,655],[784,830],[784,1006],[852,992]]], [7, [[231,1040],[299,1056],[299,1230],[292,1330],[264,1396],[246,1330],[233,1200]]], [8, [[852,1040],[784,1056],[784,1230],[791,1330],[819,1396],[837,1330],[850,1200]]], [9, [[366,860],[390,851],[690,851],[714,860],[716,1086],[704,1094],[376,1094],[364,1086]]]]
                Outline { k: 0.5; points: modelData[1]; shown: above.windowOpen(modelData[0]) } }
            Outline { k: 0.5; points: [[303,1512],[780,1512],[768,1535],[768,1680],[777,1716],[796,1740],[791,1800],[781,1812],[760,1828],[660,1838],[540,1842],[420,1838],[325,1828],[298,1810],[293,1798],[285,1740],[303,1716],[314,1680],[314,1535]]; shown: above.live && car.isOpen(4) }
        }
    }
    // From above the flakes recede as they drift across the roof.
    Repeater { model: above.white ? 46 : 0
        Picture {
            property real seed: Maths.rest(index * 0.618034, 1)
            property real run: above.seconds / (1.8 + 1.8 * seed) + Maths.rest(index * 0.41421, 1)
            property int turn: Math.floor(run)
            property real part: run - turn
            source: "img/drop.png"
            width: (6 + 6 * seed) * (1 - 0.65 * part); height: width * 1.65
            x: (index * 131 + turn * 277) % 810 - 55 + (30 + 26 * seed) * part
            y: Maths.rest(index * 211 + turn * 389, above.height) + 8 * Maths.sine(run * 5 + index)
            rotation: 65 + 24 * Maths.sine(index + run * 3)
            opacity: 0.82 * Math.min(1, part * 6) * (1 - part) * (y < 125 || y > above.height - 115 ? 0.25 : 1)
        }
    }
    Rectangle { width: 748; height: 210; gradient: Gradient { GradientStop { position: 0; color: above.white && !above.dark ? "#B3E6EEF6" : "#B305090E" } GradientStop { position: 1; color: above.white && !above.dark ? "#00E6EEF6" : "#0005090E" } } }
    Foot { height: 190 }
}
