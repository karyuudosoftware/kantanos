// KantanOS: the first page of KDE's first-start wizard (plasma-setup's "prepare" page).
// build.sh copies this over the stock page, whose only setting (the Dark Theme switch) KantanOS
// doesn't use; without it the page was blank (2026-12-13). Kan-chan says hello and what's
// coming. Kept short: the Welcome app gives the full tour after the first sign-in.
//
// Uses only what the stock page used (SetupModule, nextEnabled, contentItem, Kirigami), so a
// plasma-setup update is unlikely to break it; build.sh and verify-image.sh check it is in place.
// If one ever does, make this a KPackage module of its own (see ROADMAP.md).

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.plasmasetup.components as PlasmaSetupComponents

PlasmaSetupComponents.SetupModule {
    id: root

    nextEnabled: true

    readonly property bool ja: Qt.locale().name.indexOf("ja") === 0
    readonly property string hello: ja
        ? "こんにちは！このパソコンの準備をしましょう。だいたい2分で終わります。"
        : "Hi! Let's get your computer ready. This takes about 2 minutes."
    readonly property var steps: ja
        ? ["🌐  使う言語とキーボードを選びます",
           "🕒  住んでいる地域（時計）を選びます",
           "📶  インターネットにつなぎます（必要なときだけ）",
           "👤  あなたのアカウント（名前とパスワード）を作ります"]
        : ["🌐  Pick your language and keyboard",
           "🕒  Pick where you live, so the clock is right",
           "📶  Connect to the internet (if it isn't already)",
           "👤  Make your account: your name and a password"]
    readonly property string after: ja
        ? "そのあと、かんちゃんがパソコンの使い方を案内します。"
        : "After that, I'll show you around your new computer."

    contentItem: Item {
        RowLayout {
            anchors.centerIn: parent
            width: Math.min(parent.width - Kirigami.Units.gridUnit * 2, Kirigami.Units.gridUnit * 44)
            spacing: Kirigami.Units.gridUnit

            Image {
                Layout.preferredHeight: Math.min(root.contentItem.height * 0.9, Kirigami.Units.gridUnit * 24)
                Layout.preferredWidth: Layout.preferredHeight * sourceSize.width / Math.max(1, sourceSize.height)
                Layout.alignment: Qt.AlignVCenter
                source: "file:///usr/share/kantanos/plasma-setup/kanchan-hello.png"
                fillMode: Image.PreserveAspectFit
                smooth: true
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                spacing: Kirigami.Units.largeSpacing

                Rectangle {                              // her speech bubble
                    Layout.fillWidth: true
                    implicitHeight: helloText.implicitHeight + Kirigami.Units.gridUnit * 1.6
                    radius: Kirigami.Units.gridUnit
                    color: "white"
                    border.width: 1
                    border.color: "#b9c4d0"
                    Label {
                        id: helloText
                        anchors.fill: parent
                        anchors.margins: Kirigami.Units.gridUnit * 0.8
                        text: root.hello
                        wrapMode: Text.WordWrap
                        color: "#142033"
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.5
                        font.weight: Font.DemiBold
                    }
                }

                Repeater {
                    model: root.steps
                    delegate: Label {
                        required property string modelData
                        Layout.fillWidth: true
                        text: modelData
                        wrapMode: Text.WordWrap
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.15
                    }
                }

                Label {
                    Layout.fillWidth: true
                    Layout.topMargin: Kirigami.Units.smallSpacing
                    text: root.after
                    wrapMode: Text.WordWrap
                    color: Kirigami.Theme.disabledTextColor
                }
            }
        }
    }
}
