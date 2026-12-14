import QtQuick

// A KantanOS button: filled light blue, "ghost" (outline only) or "primary" (solid gold, dark
// label: the one main action on a page, e.g. Welcome's Next). u scales it (Welcome sizes
// everything from its window size; 1 everywhere else).
Rectangle {
    id: b
    property alias text: label.text
    property bool ghost: false
    property bool small: false
    property bool primary: false
    property real u: 1
    signal clicked()
    implicitWidth: label.implicitWidth + Math.round((small ? 26 : (primary ? 44 : 34)) * u)
    implicitHeight: Math.round((small ? 30 : (primary ? 40 : 36)) * u)
    radius: Math.round(9 * u)
    color: ghost ? (area.containsMouse ? "#1f8ec5ff" : "transparent")
         : primary ? (area.containsMouse ? "#ffe29e" : "#ffd479")
         : (area.containsMouse ? "#a9d3ff" : "#8ec5ff")
    border.width: ghost ? 1 : 0
    border.color: "#8ec5ff"
    opacity: enabled ? 1 : 0.5
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: label.text
    Keys.onReturnPressed: b.clicked()
    Keys.onSpacePressed: b.clicked()
    Rectangle {                       // keyboard focus ring
        anchors.fill: parent; anchors.margins: -3; radius: b.radius + 2
        color: "transparent"; border.width: 2; border.color: b.primary ? "white" : "#ffd479"; visible: b.activeFocus
    }
    Text {
        id: label
        anchors.centerIn: parent
        font.pixelSize: Math.round((small ? 14 : (primary ? 17 : 15)) * b.u)
        font.weight: b.primary ? Font.Bold : Font.DemiBold
        color: b.ghost ? "#8ec5ff" : (b.primary ? "#2a1e00" : "#06121f")
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: b.clicked()
    }
}
