import QtQuick

// A KantanOS button: filled light blue, or "ghost" (outline only).
Rectangle {
    id: b
    property alias text: label.text
    property bool ghost: false
    property bool small: false
    signal clicked()
    implicitWidth: label.implicitWidth + (small ? 26 : 34)
    implicitHeight: small ? 30 : 36
    radius: 9
    color: ghost ? (area.containsMouse ? "#1f8ec5ff" : "transparent") : (area.containsMouse ? "#a9d3ff" : "#8ec5ff")
    border.width: ghost ? 1 : 0
    border.color: "#8ec5ff"
    opacity: enabled ? 1 : 0.5
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: label.text
    Keys.onReturnPressed: b.clicked()
    Keys.onSpacePressed: b.clicked()
    Rectangle {                       // keyboard focus ring
        anchors.fill: parent; anchors.margins: -3; radius: 11
        color: "transparent"; border.width: 2; border.color: "#ffd479"; visible: b.activeFocus
    }
    Text {
        id: label
        anchors.centerIn: parent
        font.pixelSize: small ? 14 : 15
        font.weight: Font.DemiBold
        color: b.ghost ? "#8ec5ff" : "#06121f"
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: b.clicked()
    }
}
