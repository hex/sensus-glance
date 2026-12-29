// SPDX-License-Identifier: MIT
// A picture of a scene. It is read on Qt's own thread, so that the page goes on meanwhile; Stage.qml waits for it.
import QtQuick 2.0

Image { asynchronous: true; smooth: true }
