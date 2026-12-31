// SPDX-License-Identifier: MIT
// The parked session, one step at a time, in the diagnostics. It lies over what its step does not need: the first one needs the lines above, the others the buttons below.
import QtQuick 2.0

Rectangle {
    id: guide
    objectName: "guide"
    property int step: 0            // 0: not shown
    property var steps: [           // a title, what to do, and the marks that it needs
        ["See what comes", "Wait until Position and Speed above no longer say \u201cAsked, nothing yet\u201d. That takes a little over a minute at most. Then take a photo of this page."],
        ["Everything shut", "Shut all doors, the tailgate, the windows and the roof. Then tap All is shut now. If the answer begins with \u201cNot kept\u201d, go on all the same."],
        ["Doors, windows, roof", "Open one door, tap Door, wait 3 seconds, shut it. Each door, then Window, Tailgate, and Other for the roof. Write down which one it was and what Open says.", "Door Window Tailgate Other"],
        ["Gears", "Keep your foot on the brake. Stay 10 seconds each in P, R, N and D, and tap Gear after each change. End in P.", "Gear"],
        ["Lights", "Turn the light switch one step at a time, and tap Lights after each step.", "Lights"],
        ["Tyres", "Close this sheet with the X and tap Tyres. Compare the four pressures with the car\u2019s own display. Then open the sheet again: this guide is still here."],
        ["CarPlay", "Take a photo of the last line below. Open CarPlay for two minutes, then come back. Another line, or no guide? Then the car has ended the app: write that down."],
        ["The end", "Wait 15 seconds, then take the USB stick out. Its folder has the log of this session."]
    ]
    property var now: steps[Math.max(step, 1) - 1]
    function base(mark) { return step > 0 && (now[2] || "").indexOf(mark) >= 0 ? "#1f7f48" : "#233142" }
    visible: step > 0
    width: 708; height: 284; radius: 11
    color: "#1b2836"; border.color: look.accent; border.width: 1

    Text { x: 18; y: 10; text: guide.now[0]; color: "white"; font.pixelSize: 28; font.bold: true }
    Text { x: 690 - width; y: 13; text: "Step " + guide.step + " of " + guide.steps.length; color: "#b8b8b8"; font.pixelSize: 24 }
    Line { x: 18; y: 50; width: 672; maximumLineCount: 4; value: guide.now[1] }
    Row {
        x: 12; y: 182; spacing: 6
        SheetButton { objectName: "guideHide"; width: 224; height: 90; label: "Hide"; onTapped: guide.step = 0 }
        SheetButton { objectName: "guideBack"; width: 224; height: 90; label: "Back"; onTapped: guide.step = Math.max(1, guide.step - 1) }
        SheetButton { objectName: "guideNext"; width: 224; height: 90; label: guide.step === guide.steps.length ? "Done" : "Next"; base: "#1f7f48"; onTapped: guide.step = guide.step === guide.steps.length ? 0 : guide.step + 1 }
    }
}
