/*
 * KantanOS Money on the desktop: bank and card balances, and this month's food budget and
 * savings, from the Money app (kantan-money --summary; the widget does no sums and nothing
 * leaves this PC). The eye hides the numbers when someone else is looking at the screen.
 * Click anywhere else to open Money. "Show on my desktop" in Money adds or removes this.
 */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    property var money: null
    readonly property bool hidden: Plasmoid.configuration.hidden
    readonly property string cmd: "kantan-money --summary"

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.DefaultBackground | PlasmaCore.Types.ConfigurableBackground
    toolTipMainText: i18n("Money")
    toolTipSubText: i18n("Click to open Money")

    function amount(text) { return hidden ? "•••" : text }
    function shortDay(d) {
        if (!d) return ""
        var parts = d.split("-")
        return new Date(parts[0], parts[1] - 1, parts[2]).toLocaleDateString(Qt.locale(), "MMM d")
    }

    P5Support.DataSource {
        id: shell
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (source !== root.cmd) return
            try { root.money = JSON.parse(data.stdout) } catch (e) {}
        }
    }
    function refresh() { shell.connectSource(cmd) }
    Timer { interval: 60 * 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: root.refresh() }

    fullRepresentation: Item {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 13
        Layout.minimumHeight: Kirigami.Units.gridUnit * 9
        Layout.preferredWidth: Kirigami.Units.gridUnit * 17
        Layout.preferredHeight: page.implicitHeight + Kirigami.Units.largeSpacing * 2

        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: shell.connectSource("kantan-money")
        }

        ColumnLayout {
            id: page
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.smallSpacing

            RowLayout {
                Layout.fillWidth: true
                Kirigami.Icon { source: "wallet-open"; implicitWidth: Kirigami.Units.iconSizes.smallMedium; implicitHeight: implicitWidth }
                Kirigami.Heading { level: 4; text: i18n("Money"); Layout.fillWidth: true }
                PC.ToolButton {
                    icon.name: root.hidden ? "view-hidden" : "view-visible"
                    PC.ToolTip.text: root.hidden ? i18n("Show the numbers") : i18n("Hide the numbers")
                    PC.ToolTip.visible: hovered
                    onClicked: Plasmoid.configuration.hidden = !root.hidden
                }
            }

            PC.Label {
                visible: !root.money || root.money.empty
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                opacity: 0.8
                text: i18n("Click here to add your bank accounts and cards.")
            }

            Repeater {
                model: root.money && !root.money.empty ? root.money.accounts : []
                RowLayout {
                    Layout.fillWidth: true
                    PC.Label { text: modelData.name; elide: Text.ElideRight; Layout.fillWidth: true }
                    PC.Label {
                        text: root.amount(modelData.amount) + (modelData.card && !root.hidden ? " " + i18n("owed") : "")
                        font.bold: true
                        color: modelData.card ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
                    }
                }
            }

            RowLayout {
                visible: !!root.money && !root.money.empty && root.money.has_card
                Layout.fillWidth: true
                PC.Label { text: i18n("After paying the cards"); opacity: 0.75; Layout.fillWidth: true }
                PC.Label { text: root.money ? root.amount(root.money.after_cards) : ""; opacity: 0.75 }
            }

            Repeater {
                model: root.money && !root.money.empty ? [
                    { name: i18n("Food"), part: root.money.food, colour: Kirigami.Theme.positiveTextColor },
                    { name: i18n("Savings"), part: root.money.savings, colour: Kirigami.Theme.highlightColor }
                ].filter(x => !!x.part) : []
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: Kirigami.Units.smallSpacing
                    spacing: 2
                    RowLayout {
                        Layout.fillWidth: true
                        PC.Label { text: modelData.name; font.bold: true; Layout.fillWidth: true }
                        PC.Label {
                            text: root.hidden ? "•••" : modelData.part.main
                            color: modelData.part.over ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        height: Kirigami.Units.smallSpacing * 2
                        radius: height / 2
                        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.18)
                        Rectangle {
                            width: parent.width * modelData.part.bar
                            height: parent.height
                            radius: parent.radius
                            color: modelData.part.over ? Kirigami.Theme.negativeTextColor : modelData.colour
                        }
                    }
                    PC.Label {
                        visible: !root.hidden
                        text: modelData.part.sub
                        opacity: 0.7
                        font: Kirigami.Theme.smallFont
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }
            }

            PC.Label {
                visible: !!root.money && !root.money.empty && root.money.newest !== ""
                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.smallSpacing
                opacity: 0.6
                font: Kirigami.Theme.smallFont
                text: root.money ? i18n("From your statements up to %1", root.shortDay(root.money.newest)) : ""
            }
            Item { Layout.fillHeight: true }
        }
    }
}
