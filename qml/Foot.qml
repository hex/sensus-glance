// SPDX-License-Identifier: MIT
// The lower part of a picture is dark at any hour: the numbers stand on it.
import QtQuick 2.0

Rectangle {
    width: 748; height: 230; anchors.bottom: parent.bottom
    gradient: Gradient { GradientStop { position: 0; color: "#0005090E" } GradientStop { position: 0.6; color: "#B005090E" } GradientStop { position: 1; color: "#D905090E" } }
}
