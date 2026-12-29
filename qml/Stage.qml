// SPDX-License-Identifier: MIT
// The picture behind everything: the parked car, the car from above, the tyre that is low, or the road. The unit has little memory, so there is
// one of them at a time: it goes dark, the pictures of the one are let go, those of the next are loaded, and when all of them are there it comes up.
import QtQuick 2.0

Item {
    id: stage

    // What should be there: its kind, the scene, and for the road the look, for a tyre its corner. "" is nothing at all.
    property string wanted: root.scenery < 1 || root.placeWidth < 1 ? "" : car.driving ? "road " + car.scene + " " + car.mode
        : car.low.length ? "low dusk " + car.low[0] : car.open.length ? "above " + car.scene : "parked " + car.scene
    property string has                        // what is there, in the same words
    property string before                     // the kind that was there before it
    property var words: has.split(" ")
    property string kind: words[0]
    property string scene: words[1] || ""
    property string mode: kind === "road" ? words[2] : ""
    property int corner: kind === "low" ? Number(words[2]) : 0
    property real up: 0                        // 0: dark
    property bool sound: scenery.item !== null && scenery.item.sound     // its picture is there, and not only the plain ground
    property bool lit: up > 0.5 && sound        // the words may count on it

    onWantedChanged: {
        load.stop(); rise.stop(); fall.stop()
        if (wanted === "") { up = 0; clear() }                             // at once: a hidden window may run no animation
        else if (wanted === has) rest()
        else if (up > 0) fall.start()
        else { clear(); gap.restart() }
    }
    function clear() { if (kind) before = kind; has = ""; gap.stop() }
    function rest() { if (busy(scenery.item)) load.start(); else rise.start() }
    // whether a picture in there is still on its way
    function busy(item) {
        if (!item) return false
        if (item.status === Image.Loading) return true
        for (var i = 0; i < item.children.length; i++) if (busy(item.children[i])) return true
        return false
    }

    Loader {
        id: scenery
        anchors.fill: parent
        opacity: stage.up; visible: opacity > 0
        source: ({ parked: "Parked.qml", low: "Low.qml", above: "Above.qml", road: "Driving.qml" })[stage.kind] || ""
    }
    SequentialAnimation { id: fall
        NumberAnimation { target: stage; property: "up"; to: 0; duration: 250 }
        ScriptAction { script: { stage.clear(); gap.restart() } } }
    Timer { id: gap; interval: 60; onTriggered: { stage.has = stage.wanted; load.start() } }            // time for Qt to let the pictures go
    Timer { id: load; interval: 50; repeat: true; onTriggered: if (!stage.busy(scenery.item)) { stop(); rise.start() } }
    NumberAnimation { id: rise; target: stage; property: "up"; to: 1; duration: 500 }
}
