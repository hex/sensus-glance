// SPDX-License-Identifier: MIT
// The picture behind everything: the parked car, the tyre that is low, the car from above, or the road. The unit has little memory, so there is
// one of them at a time: it goes dark, the pictures of the one are let go, those of the next are loaded, and when all of them are there it comes up.
// A scene whose main picture cannot be had leaves the plain ground.
import QtQuick 2.0

Item {
    id: stage
    objectName: "stage"

    // What should be there: its kind, the scene, and for the road the look, for a tyre its corner. "" is nothing at all.
    property string wanted: root.scenery < 1 || root.placeWidth < 1 ? "" : car.driving ? "road " + car.scene + " " + car.mode
        : car.low.length ? "low dusk " + car.lowest : car.open.length ? "above " + car.scene : "parked " + car.scene
    property string has                        // what is there, in the same words
    property string before                     // the kind that was there before it
    property var words: has.split(" ")
    property string kind: words[0]
    property string scene: words[1] || ""
    property string mode: kind === "road" ? words[2] : ""
    // Run the parked welcome once, after the first picture is ready.
    property bool first: true
    property real welcome: 1
    property bool eligible: kind === "parked" && car.parked && !car.wrong && root.partsState === 2
    onEligibleChanged: if (!eligible) { greet.stop(); welcome = 1 }
    NumberAnimation { id: greet; target: stage; property: "welcome"; from: 0; to: 1; duration: 950 }
    function reveal() {
        if (first && eligible && sound) greet.start()
        first = false
        rise.start()
    }
    property real up: 0                        // 0: dark
    property bool sound: scenery.item !== null && scenery.item.sound       // its picture is there, and not only the plain ground
    property bool lit: up > 0.5 && sound                                  // words may count on it
    property bool rolls: kind === "road" && scenery.item !== null && (scenery.item.rolls || scenery.item.torn)       // nothing of the moving road is still to be loaded

    onWantedChanged: {
        load.stop(); rise.stop(); fall.stop()
        if (wanted === "") { up = 0; clear() }                             // at once: a hidden window may run no animation
        else if (wanted === has) load.start()
        else if (up > 0) fall.start()
        else { clear(); gap.restart() }
    }
    function clear() { gap.stop(); scenery.source = ""; if (has) before = kind; has = "" }
    function fill() {                          // the scene keeps what it is given here for as long as it lives
        var w = wanted.split(" ")
        has = wanted
        if (w[0] === "road") scenery.setSource("Driving.qml", { scene: w[1], mode: w[2] })
        else if (w[0] === "low") scenery.setSource("Low.qml", { corner: Number(w[2]) })
        else scenery.setSource(w[0] === "above" ? "Above.qml" : "Parked.qml", { scene: w[1] })
        load.start()
    }
    // whether a picture in there says so of itself: "loads" or "lost", of Picture.qml
    function any(item, what) {
        if (!item) return false
        if (item[what] === true) return true
        for (var i = 0; i < item.children.length; i++) if (any(item.children[i], what)) return true
        return false
    }

    Loader { id: scenery; anchors.fill: parent; opacity: stage.up; visible: opacity > 0 && stage.sound }
    SequentialAnimation { id: fall
        NumberAnimation { target: stage; property: "up"; to: 0; duration: 250 }
        ScriptAction { script: { stage.clear(); gap.restart() } } }
    Timer { id: gap; interval: 60; onTriggered: stage.fill() }             // time for Qt to let the pictures go
    Timer { id: load; interval: 50; repeat: true; onTriggered: if (!stage.any(scenery.item, "loads")) { stop(); stage.reveal() } }
    NumberAnimation { id: rise; target: stage; property: "up"; to: 1
        duration: stage.kind !== "road" || car.wrong ? 500 : stage.mode === "dynamic" ? 280 : stage.mode === "eco" ? 570 : stage.mode === "offroad" ? 420 : 480
        easing.type: Easing.OutCubic
    }
}
