// SPDX-License-Identifier: MIT
// A picture of the scenery, which is not in the package: the program gives it to Qt (host/provider.c). It is read on Qt's own thread, so that the page
// goes on meanwhile; Stage.qml waits for it. In the place of one that cannot be had there is a clear point, smaller than any picture that there is.
import QtQuick 2.0

Image {
    property string name                       // as in pictures/list.json, "img/p-day"; "" for none
    property bool loads: status === Image.Loading
    property bool there: status === Image.Ready && implicitWidth > 1
    property bool lost: status === Image.Error || status === Image.Ready && implicitWidth === 1
    source: name ? "image://glance/" + name : ""
    asynchronous: true; smooth: true
}
