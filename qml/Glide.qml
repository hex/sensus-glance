// SPDX-License-Identifier: MIT
// A road without blur that goes on evenly between the pictures of its loop. What lies on the ground moves, for a camera that goes ahead,
// exactly as the picture itself does when it is turned about the line of the horizon. So each picture is turned as far as the car has
// come since, and the next one comes through it. Above the horizon nothing is turned: what is there is far away.
import QtQuick 2.0

Item {
    id: glide
    property string upper                      // the sheet of the rows down to 372, as Halves wants it
    property string lower                      // the sheet of the rows below
    property int number: 30                    // of pictures in the loop
    property real at: 0                        // which picture, with its part
    property real gap: 1                       // metres from one picture to the next
    width: 748; height: 935
    Repeater { model: 2
        Item {
            id: layer
            property int nr: (Math.floor(glide.at) - 1 + index + glide.number) % glide.number
            property real gone: (glide.at - Math.floor(glide.at) + 1 - index) * glide.gap
            property real rise: 0.30424 * gone                             // the sine of lean, and flat its cosine
            property real lean: Math.asin(rise)                            // of a picture twice as large: so it can be turned far enough
            property real flat: Math.sqrt(1 - rise * rise)
            property real seam: 277 + 95.2 / (1 - 95.2 * gone / 1683)
            width: 748; height: 935; opacity: index ? glide.at - Math.floor(glide.at) : 1
            Item { y: 95; width: 748; height: 182; clip: true
                Halves { sheet: glide.upper; nr: layer.nr; across: 3; down: 5; wide: 682; high: 256; kx: 748 / 680; ky: 277.58 / 254 } }
            Item { y: 277; width: 748; height: Math.max(0, Math.min(658, layer.seam - 277)); clip: true
                Item { y: -277; width: 748; height: 935
                    transform: [ Scale { origin.x: 370; origin.y: 277; xScale: 2; yScale: 2 }, Rotation { origin.x: 370; origin.y: 277; axis { x: 1; y: 0; z: 0 } angle: layer.lean * 180 / Math.PI }, Scale { origin.x: 370; origin.y: 277; xScale: 0.5; yScale: 0.5 / layer.flat } ]
                    Halves { y: 94.96; sheet: glide.upper; nr: layer.nr; across: 3; down: 5; wide: 682; high: 256; kx: 748 / 680; ky: 277.58 / 254 } } }
            Item { y: Math.min(935, layer.seam); width: 748; height: 935 - y; clip: true
                Item { y: -layer.seam; width: 748; height: 935
                    transform: [ Scale { origin.x: 370; origin.y: 277; xScale: 2; yScale: 2 }, Rotation { origin.x: 370; origin.y: 277; axis { x: 1; y: 0; z: 0 } angle: layer.lean * 180 / Math.PI }, Scale { origin.x: 370; origin.y: 277; xScale: 0.5; yScale: 0.5 / layer.flat } ]
                    Halves { y: 371.81; sheet: glide.lower; nr: layer.nr; across: 4; down: 4; wide: 512; high: 387; kx: 748 / 510; ky: 561 / 385 } } }
        }
    }
}
