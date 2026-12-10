import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

// "How should KantanOS open this Windows program?" Two big choices in plain words, with the
// best one marked, shown when someone double-clicks an .exe or .msi.
ApplicationWindow {
    id: win
    title: "Open a Windows program"
    width: 880
    height: 680
    minimumWidth: 780
    minimumHeight: 620
    visible: true
    color: "#0f1c2e"

    // from windows-open: fileName, vmState ("ready", "setup", "installing", "cannot"), vmReason, kanchanPic
    readonly property bool vmUsable: vmState !== "cannot"
    readonly property string best: vmState === "ready" ? "windows" : "quick"

    function pick(how) {
        if (how === "windows" && !vmUsable)
            return
        chooser.choose(how)
    }

    Shortcut { sequence: "Escape"; onActivated: chooser.choose("cancel") }
    Shortcut { sequences: ["Return", "Enter"]; onActivated: win.pick(win.best) }

    background: Rectangle {
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#14263d" }
            GradientStop { position: 0.55; color: "#0f1c2e" }
            GradientStop { position: 1; color: "#12304a" }
        }
    }

    component Choice: Rectangle {
        id: c
        property string how: ""
        property string emoji: ""
        property string heading: ""
        property string sub: ""
        property string body: ""
        property string button: ""
        property bool usable: true
        readonly property bool isBest: win.best === how && usable
        Layout.fillWidth: true
        Layout.fillHeight: true
        radius: 16
        color: area.containsMouse && usable ? "#1affffff" : "#0fffffff"
        border.width: isBest ? 2 : 1
        border.color: isBest ? "#7fd99a" : "#14ffffff"
        opacity: usable ? 1 : 0.6
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: c.usable ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: win.pick(c.how)
        }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 18
            spacing: 8
            RowLayout {
                spacing: 10
                Text { text: c.emoji; font.pixelSize: 30 }
                ColumnLayout {
                    spacing: 0
                    Text { text: c.heading; font.pixelSize: 21; font.weight: Font.DemiBold; color: "#e8eef6" }
                    Text { text: c.sub; font.pixelSize: 14; color: "#8ea3bb" }
                }
                Item { Layout.fillWidth: true }
                Rectangle {
                    visible: c.isBest
                    radius: 10; color: "#7fd99a"
                    implicitWidth: bestLabel.implicitWidth + 18; implicitHeight: 26
                    Text { id: bestLabel; anchors.centerIn: parent; text: "★ Best choice"; font.pixelSize: 13; font.weight: Font.DemiBold; color: "#06121f" }
                }
            }
            Text {
                text: c.body
                textFormat: Text.StyledText
                font.pixelSize: 16; lineHeight: 1.18; color: "#cfdbe9"
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                Layout.fillHeight: true
                verticalAlignment: Text.AlignTop
            }
            Btn {
                text: c.button
                ghost: !c.isBest
                enabled: c.usable
                Layout.fillWidth: true
                onClicked: win.pick(c.how)
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 26
        spacing: 16

        RowLayout {
            spacing: 18
            Layout.fillWidth: true
            Image {
                visible: kanchanPic !== ""
                source: kanchanPic
                fillMode: Image.PreserveAspectFit
                Layout.preferredHeight: 150
                Layout.preferredWidth: 110
                smooth: true; mipmap: true
            }
            ColumnLayout {
                spacing: 6
                Layout.fillWidth: true
                Text {
                    text: "“" + fileName + "” is a Windows program"
                    font.pixelSize: 25; font.weight: Font.DemiBold; color: "#e8eef6"
                    wrapMode: Text.Wrap; Layout.fillWidth: true
                }
                Text {
                    text: "Programs made for Windows need a little help to run on KantanOS, and there are two ways to give it. "
                          + "<b>Not sure? Pick the one marked “Best choice”.</b>"
                    textFormat: Text.StyledText
                    font.pixelSize: 17; lineHeight: 1.18; color: "#cfdbe9"
                    wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
            }
        }

        RowLayout {
            spacing: 16
            Layout.fillWidth: true
            Layout.fillHeight: true
            Choice {
                how: "quick"
                emoji: "⚡"
                heading: "Quick start"
                sub: "with Wine"
                body: "<b>Wine</b> is a free helper built into KantanOS that lets it understand Windows programs by itself.<br><br>"
                      + "It starts in seconds and works with many programs, but <b>not all of them</b>."
                button: "Use Quick start"
            }
            Choice {
                how: "windows"
                emoji: "🪟"
                heading: "Real Windows"
                sub: vmState === "ready" ? "already set up on this PC" : "Windows 11, hidden in the background"
                usable: win.vmUsable
                body: vmState === "ready"
                      ? "Uses the real Windows 11 that runs hidden in the background. <b>Almost every program works.</b><br><br>"
                        + "It still opens as a normal window on your desktop, and installed programs appear in your app menu. The first start can take a minute."
                    : vmState === "installing"
                      ? "Windows is being set up on this PC right now.<br><br>"
                        + "Pick this, and the program <b>opens in Windows by itself</b> as soon as it's ready."
                    : vmState === "setup"
                      ? "Uses a real Windows 11, hidden in the background. <b>Almost every program works.</b><br><br>"
                        + "It needs a <b>one-time setup</b> first: 30 to 40 minutes, with Windows 11 from Microsoft and your own license. "
                        + "Then this program opens in it by itself."
                      : "This PC can't run Windows in the background: " + vmReason
                button: vmState === "ready" ? "Use Real Windows"
                      : vmState === "installing" ? "Open it when Windows is ready"
                      : vmState === "setup" ? "Set up Real Windows (one time)"
                      : "Not available on this PC"
            }
        }

        RowLayout {
            spacing: 12
            Layout.fillWidth: true
            Text {
                text: "💡  Tried one way and the program didn't work right? Just double-click the file again and pick the other way."
                font.pixelSize: 15; color: "#c3d0df"
                wrapMode: Text.WordWrap; Layout.fillWidth: true
            }
            Btn { text: "Cancel"; ghost: true; small: true; onClicked: chooser.choose("cancel") }
        }
    }
}
