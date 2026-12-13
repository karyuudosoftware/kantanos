// KantanOS mode chooser: full-screen tiles for Desktop, Game Mode and so on, plus the
// look (colour style) picker. Data and actions come from the "backend" object
// (see /usr/libexec/kantanos/modes); colours come from backend.look.
import QtQuick
import QtQuick.Controls
import QtQuick.Window
import org.kde.layershell as LayerShell

Window {
    id: root
    visible: true
    flags: Qt.FramelessWindowHint
    width: Screen.width
    height: Screen.height
    color: look.OVERLAY
    title: "KantanOS"

    // An overlay surface: covers the whole screen including the top bar and dock, and
    // takes the keyboard, no matter which other window opened first.
    LayerShell.Window.scope: "kantanos-modes"
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityExclusive

    readonly property var look: backend.look
    readonly property bool dark: look.DARK === "1"
    readonly property color ink: look.TEXT                        // text colour
    readonly property real u: Math.max(0.6, height / 1080)       // 1 unit = 1 px on a 1080p screen
    readonly property int tileCount: backend.modes.length + 1     // + "Add shortcut"
    // Up to six tiles sit in one row; more than that split evenly over two rows.
    readonly property int columns: tileCount <= 6 ? tileCount : Math.ceil(tileCount / 2)
    readonly property real gap: 28 * u
    readonly property real tileWidth: Math.min(250 * u, (width - 120 * u - (columns - 1) * gap) / columns)
    property int current: 0
    property string message: ""
    property bool adding: false
    property bool making: false          // the AI is choosing
    property var suggestion: null        // the tile it made: shown before it's added
    property bool finding: false         // looking up a web address by name
    property var sites: []               // addresses found, to pick from
    property string findNote: ""
    function findSite() {
        var q = addressField.text.trim() !== "" ? addressField.text : nameField.text
        if (q.trim() === "" || finding) return
        finding = true; sites = []; findNote = ""
        backend.findSite(q)
    }
    readonly property bool blocked: backend.busy !== "" || message !== "" || adding
    property bool launching: false       // a tile's opening effect is playing
    property int launched: -1            // that tile, hidden while its card flies

    function clampCurrent() { if (current >= tileCount) current = tileCount - 1; if (current < 0) current = 0 }
    function open(index) {
        if (blocked || launching) return
        if (index === backend.modes.length) {
            adding = true; suggestion = null; making = false
            askField.text = ""; nameField.text = ""; addressField.text = ""
            sites = []; findNote = ""; finding = false
            backend.prepareAdd(); askField.forceActiveFocus()
        }
        else {
            var mode = backend.modes[index]
            // the opening effect, unless the app must be downloaded first (that shows its own progress)
            if (!mode.flatpak || mode.installed) launchCard.play(index)
            backend.activate(index)
        }
    }
    function lookName() {
        for (var i = 0; i < backend.looks.length; i++)
            if (backend.looks[i].ID === look.ID) return backend.looks[i].label
        return ""
    }
    function iconFor(mode) { return mode.iconFile !== "" ? mode.iconFile : look.icons + "/" + mode.icon + ".svg" }

    Connections {
        target: backend
        function onFailed(text) { root.message = text }
        function onModesChanged() { root.clampCurrent() }
        function onSuggested(s) {
            if (!root.adding) return
            root.making = false
            root.suggestion = s
            if (!s.none) { previewName.text = s.name; previewName.forceActiveFocus() }
        }
        function onSitesFound(found) {
            if (!root.adding) return
            root.finding = false
            root.sites = found.items
            root.findNote = found.note
        }
    }

    Image {
        anchors.fill: parent
        source: look.wallpaper
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }
    Rectangle { anchors.fill: parent; color: look.OVERLAY; opacity: Number(look.OVERLAY_OPACITY) }

    // Keyboard and remote: arrows move, Enter opens, Esc goes to the desktop.
    Item {
        id: keys
        anchors.fill: parent
        focus: !root.adding
        Keys.onPressed: (event) => {
            if (root.blocked || root.launching) return
            if (event.key === Qt.Key_Right) { root.current = (root.current + 1) % root.tileCount; event.accepted = true }
            else if (event.key === Qt.Key_Left) { root.current = (root.current + root.tileCount - 1) % root.tileCount; event.accepted = true }
            else if (event.key === Qt.Key_Down) { if (root.current + root.columns < root.tileCount) root.current += root.columns; event.accepted = true }
            else if (event.key === Qt.Key_Up) { if (root.current - root.columns >= 0) root.current -= root.columns; event.accepted = true }
            else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) { root.open(root.current); event.accepted = true }
            else if (event.key === Qt.Key_Escape) { backend.desktop(); event.accepted = true }
        }
    }

    // Warning when signed in as root (no normal account was made in the installer)
    Rectangle {
        id: rootBanner
        visible: backend.isRoot
        z: 5
        anchors { top: parent.top; horizontalCenter: parent.horizontalCenter; topMargin: 28 * root.u }
        width: Math.min(parent.width - 80 * root.u, 1100 * root.u)
        height: bannerRow.implicitHeight + 32 * root.u
        radius: 18 * root.u
        color: "#f2b3261e"
        border.color: "#ffffffff"; border.width: 1
        RowLayoutLike {
            id: bannerRow
            anchors.fill: parent
            anchors.margins: 16 * root.u
        }
    }
    component RowLayoutLike: Item {
        implicitHeight: Math.max(warnText.implicitHeight, warnButton.height)
        Text {
            id: warnText
            anchors { left: parent.left; right: warnButton.left; rightMargin: 20 * root.u; verticalCenter: parent.verticalCenter }
            text: backend.text.rootWarning
            color: "white"
            wrapMode: Text.WordWrap
            font.pixelSize: 19 * root.u
        }
        Rectangle {
            id: warnButton
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            width: warnLabel.implicitWidth + 40 * root.u
            height: 50 * root.u
            radius: height / 2
            color: warnArea.containsMouse ? "#ffffff" : "#e6ffffff"
            Text { id: warnLabel; anchors.centerIn: parent; text: backend.text.createAccount; color: "#b3261e"; font.pixelSize: 19 * root.u; font.weight: Font.DemiBold }
            MouseArea { id: warnArea; anchors.fill: parent; hoverEnabled: true; onClicked: backend.createAccount() }
        }
    }

    // Clock
    Text {
        id: clock
        anchors { top: parent.top; right: parent.right; margins: 40 * root.u }
        color: root.ink; opacity: 0.85
        font.pixelSize: 30 * root.u
        Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true
                onTriggered: clock.text = Qt.formatDateTime(new Date(), Qt.locale().timeFormat(Locale.ShortFormat)) }
    }

    // The page is centred in the space above the bottom bar, never behind it. With two rows of
    // tiles the logo and gaps are smaller, so everything fits on a 1080p screen too.
    readonly property bool twoRows: tileCount > columns
    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: -bottomBar.height / 2
        spacing: (root.twoRows ? 30 : 46) * root.u
        opacity: launchCard.pageOpacity

        Image {
            anchors.horizontalCenter: parent.horizontalCenter
            source: look.logo
            height: (root.twoRows ? 130 : 190) * root.u
            fillMode: Image.PreserveAspectFit
            smooth: true; mipmap: true
        }
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 10 * root.u
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: backend.text.title
                color: root.ink
                font.pixelSize: 40 * root.u
                font.weight: Font.Light
            }
            Text {          // the keyboard hint (it used to sit over the bottom row of tiles)
                anchors.horizontalCenter: parent.horizontalCenter
                text: backend.text.hint
                color: root.ink; opacity: 0.6
                font.pixelSize: 16 * root.u
            }
        }

        Grid {
            id: grid
            anchors.horizontalCenter: parent.horizontalCenter
            columns: root.columns
            spacing: root.gap

            Repeater {
                id: tiles
                model: root.tileCount
                delegate: Item {
                    id: tile
                    required property int index
                    readonly property bool isAdd: index === backend.modes.length
                    readonly property var mode: isAdd ? null : backend.modes[index]
                    readonly property bool selected: root.current === index
                    width: root.tileWidth
                    height: 270 * root.u
                    opacity: root.launched === index ? 0 : 1

                    Rectangle {
                        id: glass
                        anchors.fill: parent
                        radius: 30 * root.u
                        color: tile.selected ? look.TILE_SELECTED : look.TILE
                        border.width: (tile.selected ? 3 : 1) * root.u
                        border.color: tile.selected ? look.ACCENT_HEX : look.TILE_BORDER
                        scale: tile.selected ? 1.06 : 1.0
                        Behavior on scale { NumberAnimation { duration: 120 } }
                        Behavior on color { ColorAnimation { duration: 120 } }

                        Column {
                            anchors.centerIn: parent
                            width: parent.width - 36 * root.u
                            spacing: 14 * root.u
                            Image {
                                anchors.horizontalCenter: parent.horizontalCenter
                                source: tile.isAdd ? look.icons + "/add.svg" : root.iconFor(tile.mode)
                                width: 96 * root.u; height: 96 * root.u
                                sourceSize.width: 192; sourceSize.height: 192
                                fillMode: Image.PreserveAspectFit
                                opacity: tile.isAdd ? 0.7 : 1.0
                            }
                            Text {
                                width: parent.width
                                horizontalAlignment: Text.AlignHCenter
                                text: tile.isAdd ? backend.text.add : tile.mode.name
                                color: root.ink
                                font.pixelSize: 25 * root.u
                                font.weight: Font.DemiBold
                                // long names ("Vintage Computers") shrink a little instead of being cut off
                                fontSizeMode: Text.HorizontalFit
                                minimumPixelSize: 17 * root.u
                                elide: Text.ElideRight
                            }
                            Text {
                                width: parent.width
                                horizontalAlignment: Text.AlignHCenter
                                text: tile.isAdd ? backend.text.addHint
                                      : (tile.mode.installed ? tile.mode.comment : backend.text.install)
                                color: root.ink; opacity: 0.7
                                font.pixelSize: 15 * root.u
                                wrapMode: Text.WordWrap
                                maximumLineCount: 3
                                elide: Text.ElideRight
                            }
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        enabled: !root.blocked && !root.launching
                        onEntered: root.current = tile.index
                        onClicked: root.open(tile.index)
                    }

                    // Remove button on the user's own shortcuts
                    Rectangle {
                        visible: !tile.isAdd && tile.mode.custom && tile.selected && !root.blocked
                        anchors { top: parent.top; right: parent.right; margins: 4 * root.u }
                        width: 36 * root.u; height: width; radius: width / 2
                        color: removeArea.containsMouse ? "#e0c0392b" : "#80000000"
                        Text { anchors.centerIn: parent; text: "×"; color: "white"; font.pixelSize: 24 * root.u }
                        MouseArea { id: removeArea; anchors.fill: parent; hoverEnabled: true
                                    onClicked: backend.removeShortcut(tile.index) }
                    }
                }
            }
        }
    }

    // Bottom bar: one calm band for the startup switch, the looks and the power buttons, so
    // nothing on it overlaps the tiles (2026-12-13: the hint text sat on the tiles, and a look's
    // name only appeared, floating, while the mouse was over its dot).
    Rectangle {
        id: bottomBar
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 104 * root.u
        color: root.dark ? "#000000" : "#ffffff"
        opacity: (root.dark ? 0.28 : 0.35) * launchCard.pageOpacity
        Rectangle { anchors { left: parent.left; right: parent.right; top: parent.top }
                    height: 1; color: root.ink; opacity: 0.25 }
    }

    // A tile's opening effect: the tile presses in, turns over like a card and grows to fill
    // the screen with the app's name on its back. It starts together with the app, so it fills
    // the wait for the app's window; with animations off in System Settings it is a quick fade.
    Flipable {
        id: launchCard
        z: 50
        visible: false
        property int index: -1
        readonly property var mode: index >= 0 && index < backend.modes.length ? backend.modes[index] : null
        readonly property real k: Math.min(1.5, backend.motion)        // 0 = no motion
        property real angle: 0
        property real press: 1
        property real pageOpacity: 1
        property real round: 30 * root.u
        scale: press

        function play(i) {
            var t = tiles.itemAt(i)
            if (!t) return
            var p = t.mapToItem(root.contentItem, 0, 0)
            index = i
            x = p.x; y = p.y; width = t.width; height = t.height
            angle = 0; press = 1.06; round = 30 * root.u; pageOpacity = 1; opacity = 1
            root.launched = i
            root.launching = true
            visible = true
            if (k > 0) motion.start(); else fade.start()
        }
        function reset() {
            motion.stop(); fade.stop()
            visible = false; pageOpacity = 1
            root.launched = -1; root.launching = false
        }

        transform: Rotation {
            origin.x: launchCard.width / 2; origin.y: launchCard.height / 2
            axis { x: 0; y: 1; z: 0 }
            angle: launchCard.angle
        }

        front: Rectangle {
            anchors.fill: parent
            radius: launchCard.round
            color: look.TILE_SELECTED
            border.width: 3 * root.u; border.color: look.ACCENT_HEX
            Rectangle { anchors.fill: parent; radius: parent.radius; color: "black"
                        opacity: Math.max(0, (1.06 - launchCard.press) * 1.2) }   // darker while pushed in
            Column {
                anchors.centerIn: parent
                width: parent.width - 36 * root.u
                spacing: 14 * root.u
                Image {
                    anchors.horizontalCenter: parent.horizontalCenter
                    source: launchCard.mode ? root.iconFor(launchCard.mode) : ""
                    width: 96 * root.u; height: 96 * root.u
                    sourceSize.width: 192; sourceSize.height: 192
                    fillMode: Image.PreserveAspectFit
                }
                Text {
                    width: parent.width; horizontalAlignment: Text.AlignHCenter
                    text: launchCard.mode ? launchCard.mode.name : ""
                    color: root.ink; font.pixelSize: 25 * root.u; font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
            }
        }
        back: Rectangle {
            anchors.fill: parent
            radius: launchCard.round
            color: Qt.alpha(look.DIALOG, 1)        // solid: it ends up covering the whole screen
            border.width: 3 * root.u; border.color: look.ACCENT_HEX
            Rectangle { anchors.fill: parent; radius: parent.radius; color: look.TILE_SELECTED }
            Rectangle { anchors.fill: parent; radius: parent.radius; color: look.ACCENT_HEX; opacity: 0.18 }
            Column {
                anchors.centerIn: parent
                width: parent.width - 60 * root.u
                spacing: 30 * root.u
                // sized from the card, so the icon and name grow with it
                Image {
                    anchors.horizontalCenter: parent.horizontalCenter
                    source: launchCard.mode ? root.iconFor(launchCard.mode) : ""
                    width: launchCard.height * 0.22; height: width
                    sourceSize.width: 512; sourceSize.height: 512
                    fillMode: Image.PreserveAspectFit
                }
                Text {
                    width: parent.width; horizontalAlignment: Text.AlignHCenter
                    text: launchCard.mode ? launchCard.mode.name : ""
                    color: root.ink
                    font.pixelSize: Math.max(20 * root.u, launchCard.height * 0.09)
                    font.weight: Font.DemiBold
                    wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                }
            }
        }

        SequentialAnimation {
            id: motion
            // 1. pushed in, like a button
            NumberAnimation { target: launchCard; property: "press"; to: 0.9; duration: 110 * launchCard.k; easing.type: Easing.OutQuad }
            NumberAnimation { target: launchCard; property: "press"; to: 0.96; duration: 90 * launchCard.k; easing.type: Easing.OutQuad }
            // 2 and 3. turns over while it grows to fill the screen; the rest of the page fades away
            ParallelAnimation {
                NumberAnimation { target: launchCard; property: "angle"; to: 180; duration: 620 * launchCard.k; easing.type: Easing.InOutCubic }
                NumberAnimation { target: launchCard; property: "press"; to: 1; duration: 620 * launchCard.k; easing.type: Easing.OutCubic }
                NumberAnimation { target: launchCard; properties: "x,y"; to: 0; duration: 700 * launchCard.k; easing.type: Easing.InOutCubic }
                NumberAnimation { target: launchCard; property: "width"; to: root.width; duration: 700 * launchCard.k; easing.type: Easing.InOutCubic }
                NumberAnimation { target: launchCard; property: "height"; to: root.height; duration: 700 * launchCard.k; easing.type: Easing.InOutCubic }
                NumberAnimation { target: launchCard; property: "round"; to: 0; duration: 700 * launchCard.k; easing.type: Easing.InCubic }
                NumberAnimation { target: launchCard; property: "pageOpacity"; to: 0; duration: 400 * launchCard.k }
            }
        }
        // animations off: the card is simply there, full screen, showing the name
        SequentialAnimation {
            id: fade
            ScriptAction { script: { launchCard.angle = 180; launchCard.press = 1; launchCard.round = 0
                                     launchCard.x = 0; launchCard.y = 0
                                     launchCard.width = root.width; launchCard.height = root.height
                                     launchCard.opacity = 0 } }
            ParallelAnimation {
                NumberAnimation { target: launchCard; property: "opacity"; to: 1; duration: 150 }
                NumberAnimation { target: launchCard; property: "pageOpacity"; to: 0; duration: 150 }
            }
        }
    }
    Connections {        // a download or an error after all: put the page back
        target: backend
        function onBusyChanged() { if (backend.busy !== "") launchCard.reset() }
        function onFailed(text) { launchCard.reset() }
    }

    // Bottom left: "show at startup" switch
    Row {
        anchors { left: parent.left; leftMargin: 36 * root.u; verticalCenter: bottomBar.verticalCenter }
        spacing: 12 * root.u
        Rectangle {
            width: 26 * root.u; height: width; radius: 6 * root.u
            anchors.verticalCenter: parent.verticalCenter
            color: backend.showAtLogin ? look.ACCENT_HEX : "transparent"
            border.color: root.ink; border.width: 1.5 * root.u
            Text { anchors.centerIn: parent; visible: backend.showAtLogin; text: "✓"; color: "white"; font.pixelSize: 18 * root.u }
        }
        Text { anchors.verticalCenter: parent.verticalCenter; text: backend.text.atStartup
               color: root.ink; opacity: 0.8; font.pixelSize: 18 * root.u }
    }
    MouseArea {
        anchors { left: parent.left; leftMargin: 24 * root.u; verticalCenter: bottomBar.verticalCenter }
        width: 420 * root.u; height: 52 * root.u
        enabled: !root.blocked
        onClicked: backend.setShowAtLogin(!backend.showAtLogin)
    }

    // Bottom centre: look picker, one swatch per colour style
    Row {
        id: lookRow
        anchors { horizontalCenter: parent.horizontalCenter; verticalCenter: bottomBar.verticalCenter }
        spacing: 14 * root.u
        property string hovered: ""      // the name shown: the dot under the mouse, else the current look
        Text { anchors.verticalCenter: parent.verticalCenter; text: backend.text.look
               color: root.ink; opacity: 0.8; font.pixelSize: 18 * root.u; rightPadding: 6 * root.u }
        Repeater {
            model: backend.looks
            delegate: Item {
                id: swatch
                required property var modelData
                readonly property bool active: modelData.ID === look.ID
                width: 44 * root.u; height: width
                anchors.verticalCenter: parent.verticalCenter
                Rectangle {       // ring
                    anchors.fill: parent; radius: width / 2
                    color: "transparent"
                    border.width: (swatch.active ? 3 : 0) * root.u
                    border.color: look.ACCENT_HEX
                }
                Rectangle {       // the look's background colour with its gradient as the centre
                    anchors.centerIn: parent
                    width: 32 * root.u; height: width; radius: width / 2
                    color: swatch.modelData.SWATCH_BG
                    border.width: 1; border.color: root.dark ? "#60ffffff" : "#40000000"
                    Rectangle {
                        anchors.centerIn: parent
                        width: 18 * root.u; height: width; radius: width / 2
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: swatch.modelData.SWATCH_A }
                            GradientStop { position: 1; color: swatch.modelData.SWATCH_B }
                        }
                    }
                }
                MouseArea { id: swatchArea; anchors.fill: parent; hoverEnabled: true; enabled: !root.blocked
                            onClicked: backend.setLook(swatch.modelData.ID) }
                Connections {
                    target: swatchArea
                    function onContainsMouseChanged() {
                        if (swatchArea.containsMouse) lookRow.hovered = swatch.modelData.label
                        else if (lookRow.hovered === swatch.modelData.label) lookRow.hovered = ""
                    }
                }
            }
        }
        Text {            // the look's name, always beside the dots (fixed width: nothing jumps)
            anchors.verticalCenter: parent.verticalCenter
            width: 170 * root.u; leftPadding: 6 * root.u
            elide: Text.ElideRight
            text: lookRow.hovered !== "" ? lookRow.hovered : root.lookName()
            color: root.ink; font.pixelSize: 18 * root.u; font.weight: Font.DemiBold
        }
    }

    // Bottom right: power
    Row {
        anchors { right: parent.right; rightMargin: 36 * root.u; verticalCenter: bottomBar.verticalCenter }
        spacing: 14 * root.u
        Repeater {
            model: [ { key: "restart", label: backend.text.restart }, { key: "shutdown", label: backend.text.shutdown } ]
            delegate: Rectangle {
                required property var modelData
                width: label.implicitWidth + 36 * root.u; height: 44 * root.u; radius: height / 2
                color: powerArea.containsMouse ? look.TILE_SELECTED : look.TILE
                border.color: look.TILE_BORDER; border.width: 1
                Text { id: label; anchors.centerIn: parent; text: modelData.label; color: root.ink; font.pixelSize: 17 * root.u }
                MouseArea { id: powerArea; anchors.fill: parent; hoverEnabled: true; enabled: !root.blocked
                            onClicked: backend.power(modelData.key) }
            }
        }
    }

    // Overlay: installing, a message, or the "new shortcut" form
    Rectangle {
        anchors.fill: parent
        visible: root.blocked
        color: look.SHADE
        MouseArea { anchors.fill: parent; hoverEnabled: true }   // swallow clicks

        Rectangle {
            anchors.centerIn: parent
            width: 640 * root.u
            height: content.implicitHeight + 72 * root.u
            radius: 28 * root.u
            color: look.DIALOG
            border.color: look.TILE_BORDER; border.width: 1

            Column {
                id: content
                anchors.centerIn: parent
                width: parent.width - 72 * root.u
                spacing: 22 * root.u

                // Installing
                BusyIndicator { visible: backend.busy !== ""; running: visible; anchors.horizontalCenter: parent.horizontalCenter
                                width: 64 * root.u; height: 64 * root.u }
                Text { visible: backend.busy !== ""; width: parent.width; text: backend.busy; color: root.ink
                       font.pixelSize: 22 * root.u; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }

                // Message
                Text { visible: root.message !== ""; width: parent.width; text: root.message; color: root.ink
                       font.pixelSize: 22 * root.u; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
                Button { visible: root.message !== ""; anchors.horizontalCenter: parent.horizontalCenter
                         text: backend.text.ok; font.pixelSize: 18 * root.u
                         onClicked: { root.message = ""; keys.forceActiveFocus() } }

                // New shortcut
                Text { visible: root.adding; text: backend.text.addTitle; color: root.ink; font.pixelSize: 28 * root.u; font.weight: Font.DemiBold }

                // Made from a few words: the AI picks an app, game or site; the tile is shown before it's added
                Text { visible: root.adding; text: backend.text.smartTitle; color: root.ink; opacity: 0.8; font.pixelSize: 17 * root.u }
                Row {
                    visible: root.adding
                    width: parent.width
                    spacing: 12 * root.u
                    TextField { id: askField; width: parent.width - makeButton.width - parent.spacing; font.pixelSize: 20 * root.u
                                placeholderText: backend.text.smartHint; enabled: !root.making
                                Keys.onReturnPressed: makeButton.clicked()
                                Keys.onEscapePressed: cancelButton.clicked() }
                    Button { id: makeButton; text: backend.text.make; font.pixelSize: 18 * root.u
                             enabled: askField.text.trim() !== "" && !root.making
                             onClicked: { root.making = true; root.suggestion = null; backend.suggest(askField.text) } }
                }
                Text { visible: root.adding && backend.aiNote !== ""; width: parent.width; text: backend.aiNote; color: root.ink
                       opacity: 0.65; font.pixelSize: 14 * root.u; wrapMode: Text.WordWrap }
                Row {
                    visible: root.adding && root.making
                    spacing: 12 * root.u
                    BusyIndicator { running: parent.visible; width: 36 * root.u; height: 36 * root.u }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: backend.text.thinking; color: root.ink; font.pixelSize: 17 * root.u }
                }
                Rectangle {
                    id: preview
                    objectName: "preview"
                    visible: root.adding && root.suggestion !== null && !root.suggestion.none
                    width: parent.width
                    height: previewRow.implicitHeight + 28 * root.u
                    radius: 18 * root.u
                    color: look.TILE_SELECTED
                    border.color: look.ACCENT_HEX; border.width: 2 * root.u
                    Row {
                        id: previewRow
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 * root.u }
                        spacing: 16 * root.u
                        Image {
                            anchors.verticalCenter: parent.verticalCenter
                            source: !preview.visible ? "" : (root.suggestion.iconFile !== "" ? root.suggestion.iconFile
                                                                                             : look.icons + "/" + root.suggestion.icon + ".svg")
                            width: 72 * root.u; height: 72 * root.u
                            sourceSize.width: 144; sourceSize.height: 144
                            fillMode: Image.PreserveAspectFit
                        }
                        Column {
                            width: parent.width - 88 * root.u
                            spacing: 6 * root.u
                            TextField { id: previewName; width: parent.width; font.pixelSize: 20 * root.u; font.weight: Font.DemiBold
                                        Keys.onReturnPressed: addItButton.clicked()
                                        Keys.onEscapePressed: cancelButton.clicked() }
                            Text { width: parent.width; text: preview.visible ? root.suggestion.comment : ""; color: root.ink
                                   opacity: 0.8; font.pixelSize: 15 * root.u; wrapMode: Text.WordWrap }
                            Text { width: parent.width; text: preview.visible ? root.suggestion.what : ""; color: root.ink
                                   font.pixelSize: 15 * root.u; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                        }
                    }
                }
                Text { visible: root.adding && root.suggestion !== null && root.suggestion.none; width: parent.width
                       text: backend.text.noMatch; color: root.ink; font.pixelSize: 17 * root.u; wrapMode: Text.WordWrap }

                Text { visible: root.adding; text: backend.text.orAddress; color: root.ink; opacity: 0.8; font.pixelSize: 17 * root.u
                       topPadding: 10 * root.u }
                Text { visible: root.adding; text: backend.text.name; color: root.ink; opacity: 0.8; font.pixelSize: 17 * root.u }
                TextField { id: nameField; visible: root.adding; width: parent.width; font.pixelSize: 20 * root.u
                            Keys.onReturnPressed: addressField.forceActiveFocus()
                            Keys.onEscapePressed: cancelButton.clicked() }
                Text { visible: root.adding; text: backend.text.address; color: root.ink; opacity: 0.8; font.pixelSize: 17 * root.u }
                Row {
                    visible: root.adding
                    width: parent.width
                    spacing: 12 * root.u
                    TextField { id: addressField; width: parent.width - findButton.width - parent.spacing; font.pixelSize: 20 * root.u
                                Keys.onReturnPressed: saveButton.clicked()
                                Keys.onEscapePressed: cancelButton.clicked() }
                    Button { id: findButton; text: backend.text.find; font.pixelSize: 18 * root.u
                             enabled: (addressField.text.trim() !== "" || nameField.text.trim() !== "") && !root.finding
                             onClicked: root.findSite() }
                }
                Text { visible: root.adding && root.sites.length === 0 && !root.finding && root.findNote === ""
                       width: parent.width; text: backend.text.findHint; color: root.ink
                       opacity: 0.65; font.pixelSize: 14 * root.u; wrapMode: Text.WordWrap }
                Row {
                    visible: root.adding && root.finding
                    spacing: 12 * root.u
                    BusyIndicator { running: parent.visible; width: 30 * root.u; height: 30 * root.u }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: backend.text.finding; color: root.ink; font.pixelSize: 16 * root.u }
                }
                Text { visible: root.adding && root.findNote !== ""; width: parent.width; text: root.findNote; color: root.ink
                       font.pixelSize: 16 * root.u; wrapMode: Text.WordWrap }
                Text { visible: root.adding && root.sites.length > 0; text: backend.text.findPick; color: root.ink
                       font.pixelSize: 16 * root.u }
                Column {
                    visible: root.adding && root.sites.length > 0
                    width: parent.width
                    spacing: 4 * root.u
                Repeater {
                    model: root.adding ? root.sites : []
                    delegate: Button {
                        required property var modelData
                        width: parent ? parent.width : 0
                        flat: true
                        font.pixelSize: 16 * root.u
                        contentItem: Column {
                            spacing: 2 * root.u
                            Text { width: parent.width; text: modelData.name + (modelData.about !== "" ? "  ·  " + modelData.about : "")
                                   color: root.ink; font.pixelSize: 16 * root.u; font.weight: Font.DemiBold; elide: Text.ElideRight }
                            Text { width: parent.width; text: modelData.url; color: look.ACCENT_HEX
                                   font.pixelSize: 14 * root.u; elide: Text.ElideRight }
                        }
                        onClicked: {
                            addressField.text = modelData.url
                            if (nameField.text.trim() === "") nameField.text = modelData.name
                            root.sites = []
                            saveButton.forceActiveFocus()
                        }
                    }
                }
                }
                Row {
                    visible: root.adding
                    anchors.right: parent.right
                    spacing: 14 * root.u
                    Button { id: cancelButton; text: backend.text.cancel; font.pixelSize: 18 * root.u
                             onClicked: { root.adding = false; root.making = false; root.suggestion = null; keys.forceActiveFocus() } }
                    Button { id: addItButton; text: backend.text.addIt; font.pixelSize: 18 * root.u
                             visible: preview.visible; highlighted: true
                             onClicked: { if (backend.addSuggested(previewName.text)) { root.adding = false; root.suggestion = null; keys.forceActiveFocus() } } }
                    Button { id: saveButton; text: backend.text.save; font.pixelSize: 18 * root.u
                             visible: !preview.visible
                             enabled: nameField.text.trim() !== "" && addressField.text.trim() !== ""
                             onClicked: {
                                 // a name rather than an address ("cbc news"): look it up instead
                                 if (addressField.text.indexOf(".") < 0 && addressField.text.indexOf("://") < 0) { root.findSite(); return }
                                 if (backend.addShortcut(nameField.text, addressField.text)) { root.adding = false; keys.forceActiveFocus() }
                                 else addressField.forceActiveFocus()
                             } }
                }
            }
        }
    }
}
