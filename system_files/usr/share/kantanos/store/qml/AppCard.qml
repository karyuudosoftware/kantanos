import QtQuick
import QtQuick.Layouts

// One app: icon, name, what it's for, stars, size, installs, and Install / Open.
Rectangle {
    id: card
    property var app: ({})
    property bool big: false
    property bool busy: false
    property string tag: ""              // e.g. HOME THEATER
    property bool showWhere: false       // App Store: "From the app store (Flathub)" etc.
    signal details()
    signal install()
    signal open()

    function meta() {
        var p = []
        if (app.rating > 0) p.push("★ " + app.rating.toFixed(1))
        if (app.download) p.push(app.download)
        if (app.installs) p.push(app.installs)
        return p.join("  ·  ")
    }

    radius: 14
    color: hover.hovered ? "#17ffffff" : "#0fffffff"
    border.width: 1
    border.color: big ? "#5a8ec5ff" : "#14ffffff"
    gradient: big ? heroGradient : null
    Gradient {
        id: heroGradient
        orientation: Gradient.Horizontal
        GradientStop { position: 0; color: "#2e8ec5ff" }
        GradientStop { position: 1; color: "#0d8ec5ff" }
    }
    implicitHeight: row.implicitHeight + (big ? 32 : 26)
    HoverHandler { id: hover; cursorShape: card.app.kind && card.app.kind !== "builtin" ? Qt.PointingHandCursor : Qt.ArrowCursor }
    TapHandler { onTapped: card.details() }

    RowLayout {
        id: row
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.margins: big ? 16 : 13
        spacing: 14
        Image {
            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: big ? 60 : 46
            Layout.preferredHeight: big ? 60 : 46
            sourceSize.width: 128; sourceSize.height: 128
            fillMode: Image.PreserveAspectFit
            asynchronous: !!card.app.icon
            source: card.app.icon ? "file://" + card.app.icon
                    : "image://theme/" + (card.app.iconName || "application-x-executable")
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            RowLayout {
                spacing: 8
                Text {
                    text: card.app.name || "…"
                    font.pixelSize: big ? 18 : 16
                    font.weight: Font.DemiBold
                    color: "#e8eef6"
                    elide: Text.ElideRight
                    Layout.fillWidth: card.tag === ""
                }
                Rectangle {
                    visible: card.tag !== ""
                    radius: 6; color: "#ffd479"
                    implicitWidth: tagText.implicitWidth + 14; implicitHeight: tagText.implicitHeight + 4
                    Text { id: tagText; anchors.centerIn: parent; text: card.tag; font.pixelSize: 12; font.bold: true; color: "#2a1e00" }
                }
                Text {
                    visible: !!card.app.verified
                    text: "✓ verified"
                    font.pixelSize: 12; color: "#9be3b0"
                }
                Item { Layout.fillWidth: card.tag !== "" }
            }
            Text {
                Layout.fillWidth: true
                text: card.app.about || ""
                wrapMode: Text.WordWrap
                maximumLineCount: 4
                elide: Text.ElideRight
                font.pixelSize: 15
                lineHeight: 1.12
                color: "#c3d0df"
            }
            Text {
                Layout.fillWidth: true
                visible: text !== ""
                text: card.meta()
                font.pixelSize: 13
                color: "#8ea3bb"
                wrapMode: Text.WordWrap
            }
            Text {
                Layout.fillWidth: true
                visible: (card.showWhere || ["maker", "fedora", "github", "web", "ubuntu"].indexOf(card.app.kind) >= 0) && !!card.app.where
                text: card.app.where || ""
                font.pixelSize: 12
                color: "#7d93ab"
            }
            RowLayout {
                Layout.topMargin: 4
                spacing: 10
                Text {
                    visible: !!card.app.installed && !card.busy
                    text: "✓ On this PC"
                    font.pixelSize: 14; color: "#9be3b0"
                }
                Btn {
                    visible: !!card.app.installed && !card.busy && card.app.kind !== "maker" && card.app.kind !== "fedora"
                    small: !card.big
                    ghost: !card.big
                    text: card.app.openLabel || "Open"
                    onClicked: card.open()
                }
                Btn {
                    visible: !card.app.installed && !card.busy && !!card.app.kind
                    small: !card.big
                    text: card.app.kind === "web" ? "Get it" : "Install"
                    onClicked: card.install()
                }
                Text {
                    visible: card.busy
                    text: "Working on it… (see its window)"
                    font.pixelSize: 14; color: "#ffd479"
                }
            }
        }
    }
}
