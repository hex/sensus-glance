// SPDX-License-Identifier: MIT
// The corners of the picture are darker than its middle, as through a lens; less so in the small tile. It lies over the scene and under all words.
import QtQuick 2.0

Picture {
    property bool pale: false                  // by day, before a pale sky
    name: pale ? "img/vignette-day" : "img/vignette"
    opacity: (pale ? 0.62 : 1) * (root.full ? 1 : 0.38)
}
