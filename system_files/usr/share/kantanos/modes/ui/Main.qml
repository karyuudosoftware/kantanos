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
    readonly property real gap: 28 * u
    // Tiles are Small (1 x 1), Wide (2 x 1) or Large (2 x 2) and are packed in order into a grid.
    // The grid picks the number of columns that gives the biggest tiles in the space between the
    // heading and the bottom bar: one long row on a wide screen, more rows on a narrow one.
    function spanOf(i) {
        if (i >= backend.modes.length) return [1, 1]
        var size = backend.modes[i].size
        return size === 4 ? [2, 2] : (size === 2 ? [2, 1] : [1, 1])
    }
    function pack(cols) {
        var taken = ({}), pos = [], rows = 0, lastR = 0, lastC = -1
        for (var i = 0; i < tileCount; i++) {
            var sp = spanOf(i), w = Math.min(sp[0], cols), h = sp[1], placed = false
            var isAdd = i === backend.modes.length          // "Add shortcut" always comes after the rest
            for (var r = isAdd ? lastR : 0; !placed; r++) {
                for (var c = (isAdd && r === lastR) ? lastC + 1 : 0; c + w <= cols && !placed; c++) {
                    var free = true
                    for (var dr = 0; dr < h && free; dr++)
                        for (var dc = 0; dc < w; dc++)
                            if (taken[(r + dr) + ":" + (c + dc)]) { free = false; break }
                    if (!free) continue
                    for (dr = 0; dr < h; dr++) for (dc = 0; dc < w; dc++) taken[(r + dr) + ":" + (c + dc)] = true
                    pos.push({ c: c, r: r, w: w, h: h })
                    if (r > lastR || (r === lastR && c > lastC)) { lastR = r; lastC = c + w - 1 }
                    rows = Math.max(rows, r + h)
                    placed = true
                }
            }
        }
        return { pos: pos, rows: rows, cols: cols }
    }
    readonly property real availWidth: width - 120 * u
    readonly property real availHeight: height - 104 * u - 330 * u      // bottom bar, heading
    readonly property var layout: {
        var units = 0
        for (var i = 0; i < tileCount; i++) units += spanOf(i)[0] * spanOf(i)[1]
        var best = null
        for (var cols = Math.max(1, Math.min(8, units)); cols >= 1; cols--) {
            var L = pack(cols)
            var used = 0
            for (var j = 0; j < L.pos.length; j++) used = Math.max(used, L.pos[j].c + L.pos[j].w)
            if (used < cols) continue                                  // an empty column: pointless
            var byWidth = (availWidth - (cols - 1) * gap) / cols
            var byHeight = (availHeight - (L.rows - 1) * gap) / L.rows * 250 / 270
            L.cellW = Math.max(60 * u, Math.min(250 * u, byWidth, byHeight))
            L.cellH = L.cellW * 270 / 250
            if (!best || L.cellW > best.cellW + 0.5) best = L
        }
        return best
    }
    readonly property int columns: layout.cols
    property int current: 0
    property bool arranging: false       // "Arrange tiles": drag to move, size buttons
    property int dragging: -1            // the tile being dragged
    property bool searchingWeb: false    // the web search inside "Add shortcut"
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
        if (blocked || launching || arranging) return
        if (index === backend.modes.length) {
            adding = true; suggestion = null; making = false
            askField.text = ""; nameField.text = ""; addressField.text = ""
            sites = []; findNote = ""; finding = false; searchingWeb = false; arranging = false
            backend.prepareAdd(); askField.forceActiveFocus()
        }
        else {
            var mode = backend.modes[index]
            // the opening effect, unless the app must be downloaded first (that shows its own progress)
            if (!mode.flatpak || mode.installed) launchCard.play(index)
            backend.activate(index)
        }
    }
    // Arrow keys: to the nearest tile that way (tiles have different sizes, so not "+ columns")
    function step(dx, dy) {
        var P = layout.pos, cur = P[current]
        if (!cur) return
        var cx = cur.c + cur.w / 2, cy = cur.r + cur.h / 2, best = -1, bestD = 1e9
        for (var i = 0; i < P.length; i++) {
            if (i === current) continue
            var ddx = P[i].c + P[i].w / 2 - cx, ddy = P[i].r + P[i].h / 2 - cy
            if ((dx > 0 && ddx <= 0.01) || (dx < 0 && ddx >= -0.01) || (dy > 0 && ddy <= 0.01) || (dy < 0 && ddy >= -0.01)) continue
            var d = dx !== 0 ? Math.abs(ddx) + 2 * Math.abs(ddy) : Math.abs(ddy) + 2 * Math.abs(ddx)
            if (d < bestD) { bestD = d; best = i }
        }
        if (best >= 0) current = best
        else if (dx !== 0) current = (current + dx + tileCount) % tileCount
    }
    function resize(i, way) {
        var sizes = [1, 2, 4], at = sizes.indexOf(backend.modes[i].size)
        backend.setTileSize(i, sizes[(at + way + 3) % 3])
    }
    function sizeName(size) { return backend.text["size" + size] }
    function startWebSearch(q) {
        q = q.trim()
        if (q === "") return
        root.searchingWeb = true
        if (webSearch.item) webSearch.item.start(q)
        else webSearch.pending = q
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
            else root.startWebSearch(askField.text)           // not an app: look on the web
        }
        function onSitesFound(found) {
            if (!root.adding) return
            root.finding = false
            root.sites = found.items
            root.findNote = found.note
            if (found.items.length === 0 && found.note === backend.text.findNone)
                root.startWebSearch(addressField.text.trim() !== "" ? addressField.text : nameField.text)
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
            var dx = event.key === Qt.Key_Right ? 1 : (event.key === Qt.Key_Left ? -1 : 0)
            var dy = event.key === Qt.Key_Down ? 1 : (event.key === Qt.Key_Up ? -1 : 0)
            if (root.arranging) {
                var last = backend.modes.length - 1
                if ((dx || dy) && root.current <= last) {
                    var to = Math.max(0, Math.min(last, root.current + (dx || dy)))
                    backend.moveTile(root.current, to); root.current = to
                }
                else if ((event.key === Qt.Key_Plus || event.key === Qt.Key_Equal) && root.current <= last) root.resize(root.current, 1)
                else if (event.key === Qt.Key_Minus && root.current <= last) root.resize(root.current, -1)
                else if (event.key === Qt.Key_Escape || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) root.arranging = false
                event.accepted = true
                return
            }
            if (dx || dy) { root.step(dx, dy); event.accepted = true }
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
    readonly property bool twoRows: layout.rows > 1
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
                width: Math.min(implicitWidth, root.width * 0.7)
                horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                text: root.arranging ? backend.text.arrangeHint : backend.text.hint
                color: root.ink; opacity: root.arranging ? 0.9 : 0.6
                font.pixelSize: 16 * root.u
            }
        }

        Item {
            id: board
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property real cw: root.layout.cellW
            readonly property real ch: root.layout.cellH
            width: root.layout.cols * cw + (root.layout.cols - 1) * root.gap
            height: root.layout.rows * ch + (root.layout.rows - 1) * root.gap

            Repeater {
                id: tiles
                model: root.tileCount
                delegate: Item {
                    id: tile
                    required property int index
                    readonly property bool isAdd: index === backend.modes.length
                    readonly property var mode: isAdd ? null : backend.modes[index]
                    readonly property bool selected: root.current === index
                    readonly property var spot: root.layout.pos[index] || ({ c: 0, r: 0, w: 1, h: 1 })
                    readonly property bool isLive: !isAdd && mode.live !== ""
                    readonly property real k: board.cw / (250 * root.u)           // smaller tiles, smaller text
                    property real dragX: 0
                    property real dragY: 0
                    x: spot.c * (board.cw + root.gap)
                    y: spot.r * (board.ch + root.gap)
                    width: spot.w * board.cw + (spot.w - 1) * root.gap
                    height: spot.h * board.ch + (spot.h - 1) * root.gap
                    z: root.dragging === index ? 10 : 0
                    opacity: root.launched === index ? 0 : 1
                    transform: Translate { x: tile.dragX; y: tile.dragY }
                    Behavior on x { enabled: root.dragging < 0; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    Behavior on y { enabled: root.dragging < 0; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    Behavior on height { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

                    Rectangle {
                        id: glass
                        anchors.fill: parent
                        radius: 30 * root.u * Math.min(1, tile.k)
                        color: tile.selected ? look.TILE_SELECTED : look.TILE
                        border.width: (tile.selected ? 3 : 1) * root.u
                        border.color: tile.selected ? look.ACCENT_HEX : look.TILE_BORDER
                        scale: root.dragging === tile.index ? 1.04 : (tile.selected && !root.arranging ? 1.06 : 1.0)
                        Behavior on scale { NumberAnimation { duration: 120 } }
                        Behavior on color { ColorAnimation { duration: 120 } }

                        // A live tile: the picture fills it, with the name along the bottom
                        Loader {
                            id: liveView
                            visible: !(item && item.failed)
                            anchors.fill: parent
                            anchors.margins: 8 * root.u
                            active: tile.isLive
                            clip: true
                            Component.onCompleted: if (tile.isLive) setSource(tile.mode.liveKind === "page" ? "LivePage.qml" : "LiveVideo.qml",
                                                                             { kind: tile.mode.liveKind, url: tile.mode.live })
                        }
                        Rectangle {
                            visible: tile.isLive && !root.arranging && !(liveView.item && liveView.item.failed)
                            anchors { left: liveView.left; right: liveView.right; bottom: liveView.bottom }
                            height: liveName.implicitHeight + 18 * root.u
                            gradient: Gradient {
                                GradientStop { position: 0; color: "#00000000" }
                                GradientStop { position: 1; color: "#cc000000" }
                            }
                            Text {
                                id: liveName
                                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 12 * root.u }
                                text: tile.isLive ? "● " + tile.mode.name : ""
                                color: "white"; font.pixelSize: 21 * root.u * Math.min(1, tile.k); font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }
                        }

                        Column {
                            visible: !tile.isLive || (liveView.item && liveView.item.failed)
                            anchors.centerIn: parent
                            anchors.verticalCenterOffset: root.arranging && !tile.isAdd ? -24 * root.u : 0
                            width: parent.width - 36 * root.u * tile.k
                            spacing: 14 * root.u * tile.k
                            Image {
                                anchors.horizontalCenter: parent.horizontalCenter
                                source: tile.isAdd ? look.icons + "/add.svg" : root.iconFor(tile.mode)
                                width: 96 * root.u * tile.k; height: width
                                sourceSize.width: 192; sourceSize.height: 192
                                fillMode: Image.PreserveAspectFit
                                opacity: tile.isAdd ? 0.7 : 1.0
                            }
                            Text {
                                width: parent.width
                                horizontalAlignment: Text.AlignHCenter
                                text: tile.isAdd ? backend.text.add : tile.mode.name
                                color: root.ink
                                font.pixelSize: 25 * root.u * tile.k
                                font.weight: Font.DemiBold
                                // long names ("Vintage Computers") shrink a little instead of being cut off
                                fontSizeMode: Text.HorizontalFit
                                minimumPixelSize: 14 * root.u
                                elide: Text.ElideRight
                            }
                            Text {
                                width: parent.width
                                visible: !root.arranging || tile.isAdd     // the size button takes its place
                                horizontalAlignment: Text.AlignHCenter
                                text: tile.isAdd ? backend.text.addHint
                                      : (tile.isLive ? backend.text.liveOffline
                                         : (tile.mode.installed ? tile.mode.comment : backend.text.install))
                                color: root.ink; opacity: 0.7
                                font.pixelSize: 15 * root.u * Math.max(0.8, tile.k)
                                wrapMode: Text.WordWrap
                                maximumLineCount: 3
                                elide: Text.ElideRight
                            }
                        }
                    }

                    MouseArea {
                        id: tileArea
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        enabled: !root.blocked && !root.launching
                        property point start
                        onEntered: root.current = tile.index
                        onPressed: (mouse) => {
                            start = mapToItem(board, mouse.x, mouse.y)
                            if (root.arranging && !tile.isAdd) root.dragging = tile.index
                        }
                        onPositionChanged: (mouse) => {
                            if (root.dragging !== tile.index) return
                            var p = mapToItem(board, mouse.x, mouse.y)
                            tile.dragX = p.x - start.x; tile.dragY = p.y - start.y
                        }
                        onReleased: (mouse) => {
                            if (root.dragging !== tile.index) return
                            // dropped on another tile: take its place
                            var cx = tile.x + tile.width / 2 + tile.dragX, cy = tile.y + tile.height / 2 + tile.dragY
                            var to = -1
                            for (var i = 0; i < backend.modes.length; i++) {
                                var o = tiles.itemAt(i)
                                if (i !== tile.index && o && cx >= o.x && cx <= o.x + o.width && cy >= o.y && cy <= o.y + o.height) to = i
                            }
                            tile.dragX = 0; tile.dragY = 0
                            root.dragging = -1
                            if (to >= 0) { backend.moveTile(tile.index, to); root.current = to }
                        }
                        onClicked: (mouse) => {
                            if (mouse.button === Qt.RightButton) { if (!tile.isAdd) { root.arranging = true; root.current = tile.index } }
                            else if (!root.arranging) root.open(tile.index)
                        }
                    }

                    // Arrange tiles: the size button
                    Rectangle {
                        visible: root.arranging && !tile.isAdd
                        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 14 * root.u }
                        width: sizeText.implicitWidth + 34 * root.u; height: 40 * root.u; radius: height / 2
                        color: sizeArea.containsMouse ? look.ACCENT_HEX : "#cc000000"
                        border.color: "#80ffffff"; border.width: 1
                        Text { id: sizeText; anchors.centerIn: parent; color: "white"; font.pixelSize: 17 * root.u
                               text: tile.isAdd ? "" : "⤢  " + root.sizeName(tile.mode.size) }
                        MouseArea { id: sizeArea; anchors.fill: parent; hoverEnabled: true
                                    onClicked: root.resize(tile.index, 1) }
                    }

                    // Remove button on the user's own shortcuts
                    Rectangle {
                        visible: !tile.isAdd && tile.mode.custom && (tile.selected || root.arranging) && !root.blocked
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

    // Bottom right: arrange the tiles, power
    Row {
        anchors { right: parent.right; rightMargin: 36 * root.u; verticalCenter: bottomBar.verticalCenter }
        spacing: 14 * root.u
        Repeater {
            model: [ { key: "arrange", label: root.arranging ? "✓  " + backend.text.done : backend.text.arrange },
                     { key: "restart", label: backend.text.restart }, { key: "shutdown", label: backend.text.shutdown } ]
            delegate: Rectangle {
                required property var modelData
                width: label.implicitWidth + 36 * root.u; height: 44 * root.u; radius: height / 2
                color: powerArea.containsMouse ? look.TILE_SELECTED : look.TILE
                border.color: look.TILE_BORDER; border.width: 1
                Text { id: label; anchors.centerIn: parent; text: modelData.label; color: root.ink; font.pixelSize: 17 * root.u }
                MouseArea { id: powerArea; anchors.fill: parent; hoverEnabled: true; enabled: !root.blocked
                            onClicked: {
                                if (modelData.key === "arrange") { root.arranging = !root.arranging; keys.forceActiveFocus() }
                                else backend.power(modelData.key)
                            } }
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
            width: root.searchingWeb ? Math.min(root.width * 0.86, 1500 * root.u) : 640 * root.u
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
                Text { visible: root.adding && !root.searchingWeb; text: backend.text.smartTitle; color: root.ink; opacity: 0.8; font.pixelSize: 17 * root.u }
                Row {
                    visible: root.adding && !root.searchingWeb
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
                Text { visible: root.adding && !root.searchingWeb && backend.aiNote !== ""; width: parent.width; text: backend.aiNote; color: root.ink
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
                       text: backend.text.noMatchWeb; color: root.ink; font.pixelSize: 17 * root.u; wrapMode: Text.WordWrap }

                Text { visible: root.adding && !root.searchingWeb; text: backend.text.orAddress; color: root.ink; opacity: 0.8; font.pixelSize: 17 * root.u
                       topPadding: 10 * root.u }
                Text { visible: root.adding && !root.searchingWeb; text: backend.text.name; color: root.ink; opacity: 0.8; font.pixelSize: 17 * root.u }
                TextField { id: nameField; visible: root.adding && !root.searchingWeb; width: parent.width; font.pixelSize: 20 * root.u
                            Keys.onReturnPressed: addressField.forceActiveFocus()
                            Keys.onEscapePressed: cancelButton.clicked() }
                Text { visible: root.adding && !root.searchingWeb; text: backend.text.address; color: root.ink; opacity: 0.8; font.pixelSize: 17 * root.u }
                Row {
                    visible: root.adding && !root.searchingWeb
                    width: parent.width
                    spacing: 12 * root.u
                    TextField { id: addressField; width: parent.width - findButton.width - webButton.width - 2 * parent.spacing
                                font.pixelSize: 20 * root.u
                                Keys.onReturnPressed: saveButton.clicked()
                                Keys.onEscapePressed: cancelButton.clicked()
                                onTextChanged: {
                                    var kind = backend.liveKindFor(text)
                                    liveBox.kind = kind
                                    liveBox.checked = kind === "video" || kind === "image" || kind === "youtube"
                                } }
                    Button { id: findButton; text: backend.text.find; font.pixelSize: 18 * root.u
                             enabled: (addressField.text.trim() !== "" || nameField.text.trim() !== "") && !root.finding
                             onClicked: root.findSite() }
                    Button { id: webButton; text: backend.text.searchWeb; font.pixelSize: 18 * root.u
                             enabled: addressField.text.trim() !== "" || nameField.text.trim() !== "" || askField.text.trim() !== ""
                             onClicked: root.startWebSearch(addressField.text.trim() !== "" && addressField.text.indexOf("://") < 0 ? addressField.text
                                                            : (nameField.text.trim() !== "" ? nameField.text : askField.text)) }
                }
                CheckBox {
                    id: liveBox
                    property string kind: ""
                    visible: root.adding && !root.searchingWeb && kind !== ""
                    enabled: kind !== "video"                   // a stream can only be shown live
                    text: backend.text.live
                    font.pixelSize: 17 * root.u
                }
                Text { visible: liveBox.visible && liveBox.checked; width: parent.width; text: backend.text.liveNote
                       color: root.ink; opacity: 0.65; font.pixelSize: 14 * root.u; wrapMode: Text.WordWrap }

                // The web search, inside the panel
                Loader {
                    id: webSearch
                    property string pending: ""
                    visible: root.adding && root.searchingWeb
                    active: root.adding && root.searchingWeb
                    width: parent.width
                    height: active ? root.height * 0.72 : 0
                    source: "WebSearch.qml"
                    onLoaded: {
                        item.u = root.u; item.ink = root.ink; item.accent = look.ACCENT_HEX; item.text = backend.text
                        if (pending !== "") { item.start(pending); pending = "" }
                    }
                    Connections {
                        target: webSearch.item
                        function onPicked(url, title) {
                            addressField.text = url
                            var name = title.replace(/\s*[-|–—·:]\s*(YouTube|Facebook|Twitch)\s*$/i, "").trim()
                            if (nameField.text.trim() === "" || nameField.text === askField.text)
                                nameField.text = name.length > 0 && name.length < 50 ? name : askField.text
                            root.searchingWeb = false
                            root.suggestion = null
                            nameField.forceActiveFocus()
                        }
                        function onClosed() { root.searchingWeb = false }
                    }
                }
                Text { visible: root.adding && !root.searchingWeb && root.sites.length === 0 && !root.finding && root.findNote === ""
                       width: parent.width; text: backend.text.findHint; color: root.ink
                       opacity: 0.65; font.pixelSize: 14 * root.u; wrapMode: Text.WordWrap }
                Row {
                    visible: root.adding && root.finding
                    spacing: 12 * root.u
                    BusyIndicator { running: parent.visible; width: 30 * root.u; height: 30 * root.u }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: backend.text.finding; color: root.ink; font.pixelSize: 16 * root.u }
                }
                Text { visible: root.adding && !root.searchingWeb && root.findNote !== ""; width: parent.width; text: root.findNote; color: root.ink
                       font.pixelSize: 16 * root.u; wrapMode: Text.WordWrap }
                Text { visible: root.adding && !root.searchingWeb && root.sites.length > 0; text: backend.text.findPick; color: root.ink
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
                             onClicked: { root.adding = false; root.making = false; root.suggestion = null; root.searchingWeb = false; keys.forceActiveFocus() } }
                    Button { id: addItButton; text: backend.text.addIt; font.pixelSize: 18 * root.u
                             visible: preview.visible; highlighted: true
                             onClicked: { if (backend.addSuggested(previewName.text)) { root.adding = false; root.suggestion = null; keys.forceActiveFocus() } } }
                    Button { id: saveButton; text: backend.text.save; font.pixelSize: 18 * root.u
                             visible: !preview.visible && !root.searchingWeb
                             enabled: nameField.text.trim() !== "" && addressField.text.trim() !== ""
                             onClicked: {
                                 // a name rather than an address ("cbc news"): look it up instead
                                 if (addressField.text.indexOf(".") < 0 && addressField.text.indexOf("://") < 0) { root.findSite(); return }
                                 if (backend.addShortcut(nameField.text, addressField.text, liveBox.visible && liveBox.checked)) { root.adding = false; keys.forceActiveFocus() }
                                 else addressField.forceActiveFocus()
                             } }
                }
            }
        }
    }
}
