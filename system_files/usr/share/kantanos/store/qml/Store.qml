import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

// KantanOS App Store: one search over the app store (Flathub), apps' makers, a few checked
// GitHub apps and Fedora's library; star ratings, installs and sizes shown before installing.
ApplicationWindow {
    id: win
    title: "App Store"
    width: Math.min(1240, Screen.desktopAvailableWidth * 0.94)
    height: Math.min(800, Screen.desktopAvailableHeight * 0.92)
    minimumWidth: 860
    minimumHeight: 560
    visible: true
    color: "#0f1c2e"

    property string view: "home"          // home, cat:<id>, search, installed
    property string viewTitle: ""
    property var lists: ({})               // tag -> cards
    property var busyKeys: ({})
    property string searchTag: ""
    property string searchNotice: ""
    property var app: null                 // the app page, when open
    property bool loadingApp: false
    readonly property var shelfTitles: JSON.parse(store.shelfTitles())
    readonly property var cats: JSON.parse(store.categories())
    readonly property var catEmoji: ({ "AudioVideo": "🎬", "Game": "🎮", "Graphics": "🎨", "Office": "📄",
                                        "Education": "🎓", "Network": "🌐", "Utility": "🧰" })

    function cardsFor(tag) { return lists[tag] || [] }
    function show(v, title) {
        app = null; view = v; viewTitle = title || ""
        if (v.indexOf("cat:") === 0 && !lists[v]) store.category(v.slice(4))
        if (v === "installed") store.installed()
    }
    function doSearch(text) {
        if (text.trim() === "") { show("home"); return }
        app = null; view = "search"; viewTitle = "Results for “" + text.trim() + "”"
        searchNotice = "Looking…"
        var l = lists; l["search"] = []; lists = l
        searchTag = store.search(text.trim())
    }
    function openApp(key) { if (!key || key.indexOf("builtin:") === 0) return; loadingApp = true; app = ({ key: key }); store.open_detail(key) }

    Connections {
        target: store
        function onCards(tag, json) {
            var l = win.lists
            if (tag.indexOf("search:") === 0) { if (tag !== win.searchTag) return; tag = "search"; if (win.searchNotice === "Looking…") win.searchNotice = "" }
            l[tag] = JSON.parse(json); win.lists = l; win.listsChanged()
        }
        function onNotice(tag, text) { if (tag === win.searchTag) win.searchNotice = text }
        function onDetail(json) { var c = JSON.parse(json); if (win.app && win.app.key === c.key) { win.app = c; win.loadingApp = false } }
        function onChanged(json) {
            var c = JSON.parse(json), l = win.lists
            for (var t in l) for (var i = 0; i < l[t].length; i++) if (l[t][i].key === c.key) l[t][i] = c
            win.lists = l; win.listsChanged()
            if (win.app && win.app.key === c.key) { var a = win.app; a.installed = c.installed; win.app = a; win.appChanged() }
            if (win.view === "installed") store.installed()
        }
        function onWorking(key, on) { var b = win.busyKeys; b[key] = on; win.busyKeys = b; win.busyKeysChanged() }
    }

    Component.onCompleted: {
        store.shelves("shelf")
        store.popular()
        if (startSearch !== "") { searchBox.text = startSearch; doSearch(startSearch) }
        if (startApp !== "") openApp(startApp)
    }
    Shortcut { sequence: "Ctrl+F"; onActivated: searchBox.forceActiveFocus() }
    Shortcut { sequences: ["Escape", "Alt+Left", "Back"]; onActivated: if (win.app) win.app = null }

    background: Rectangle {
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#14263d" }
            GradientStop { position: 0.55; color: "#0f1c2e" }
            GradientStop { position: 1; color: "#12304a" }
        }
    }

    component Section: Text { font.pixelSize: 13; font.letterSpacing: 1.2; font.capitalization: Font.AllUppercase; color: "#8ea3bb"; Layout.topMargin: 8 }
    component Card: AppCard {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredWidth: 100
        busy: !!win.busyKeys[app.key]
        onDetails: win.openApp(app.key)
        onInstall: store.install(app.key)
        onOpen: store.open(app.key)
    }
    component Grid: GridLayout {
        property var cards: []
        columns: Math.max(1, Math.floor(width / 330))
        columnSpacing: 14; rowSpacing: 14
        Layout.fillWidth: true
        Repeater { model: parent.cards; delegate: Card { required property var modelData; app: modelData } }
    }
    component NavItem: Rectangle {
        property string label: ""
        property string target: ""
        property bool on: win.view === target && !win.app
        Layout.fillWidth: true
        implicitHeight: 38
        radius: 10
        color: on ? "#8ec5ff" : (navArea.containsMouse ? "#14ffffff" : "transparent")
        activeFocusOnTab: true
        Keys.onReturnPressed: win.show(target, label)
        border.width: activeFocus ? 2 : 0; border.color: "#ffd479"
        Accessible.role: Accessible.Button
        Accessible.name: label
        Text {
            anchors.verticalCenter: parent.verticalCenter
            x: 12
            text: parent.label
            font.pixelSize: 15
            font.weight: parent.on ? Font.DemiBold : Font.Normal
            color: parent.on ? "#06121f" : "#d5e0ec"
        }
        MouseArea { id: navArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: win.show(parent.target, parent.label) }
    }
    component Waiting: Text { text: "Loading…"; font.pixelSize: 14; color: "#8ea3bb" }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ---------- left: where to look ----------
        ColumnLayout {
            Layout.preferredWidth: 230
            Layout.fillHeight: true
            Layout.margins: 14
            spacing: 4
            RowLayout {
                spacing: 10; Layout.bottomMargin: 14; Layout.leftMargin: 6
                Text { text: "🛍️"; font.pixelSize: 26 }
                Text { text: "App Store"; font.pixelSize: 20; font.weight: Font.DemiBold; color: "#e8eef6" }
            }
            NavItem { label: "🏠  Home"; target: "home" }
            Section { text: "Kinds of apps"; Layout.leftMargin: 8; Layout.topMargin: 14 }
            Repeater {
                model: win.cats
                delegate: NavItem { required property var modelData; label: (win.catEmoji[modelData.id] || "•") + "  " + modelData.title; target: "cat:" + modelData.id }
            }
            Item { Layout.fillHeight: true }
            NavItem { label: "✓  On this PC"; target: "installed" }
        }
        Rectangle { Layout.fillHeight: true; width: 1; color: "#14ffffff" }

        // ---------- right ----------
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            RowLayout {                                    // search
                Layout.fillWidth: true
                Layout.margins: 14; Layout.leftMargin: 22; Layout.rightMargin: 22
                spacing: 10
                Btn { visible: !!win.app; ghost: true; small: true; text: "‹ Back"; onClicked: win.app = null }
                TextField {
                    id: searchBox
                    Layout.fillWidth: true
                    placeholderText: "Search for an app, for example VLC, Zoom or NordVPN"
                    placeholderTextColor: "#8ea3bb"
                    color: "#e8eef6"
                    font.pixelSize: 16
                    leftPadding: 40
                    background: Rectangle { radius: 12; color: "#14ffffff"; border.width: 1; border.color: searchBox.activeFocus ? "#8ec5ff" : "#22ffffff"
                        Text { text: "🔎"; font.pixelSize: 16; anchors.verticalCenter: parent.verticalCenter; x: 13 } }
                    implicitHeight: 44
                    onAccepted: win.doSearch(text)
                    Accessible.name: "Search for an app"
                }
                Btn { text: "Search"; onClicked: win.doSearch(searchBox.text) }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: "#14ffffff" }

            StackLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: win.app ? 1 : 0

                // ----- lists -----
                ScrollView {
                    id: listScroll
                    contentWidth: availableWidth
                    clip: true
                    ColumnLayout {
                        width: listScroll.availableWidth - 44
                        x: 22
                        spacing: 12
                        Item { Layout.preferredHeight: 8 }

                        // home
                        Repeater {
                            model: win.view === "home" ? win.shelfTitles : []
                            delegate: ColumnLayout {
                                required property int index
                                required property string modelData
                                Layout.fillWidth: true
                                spacing: 10
                                Section { text: modelData }
                                Waiting { visible: win.cardsFor("shelf" + index).length === 0 }
                                Grid { cards: win.cardsFor("shelf" + index) }
                            }
                        }
                        Section { visible: win.view === "home"; text: "Most installed in the app store this month" }
                        Grid { visible: win.view === "home"; cards: win.view === "home" ? win.cardsFor("popular") : [] }

                        // a kind of app, search results, installed
                        Text {
                            visible: win.view !== "home"
                            text: win.view === "installed" ? "On this PC" : win.viewTitle
                            font.pixelSize: 26; font.weight: Font.DemiBold; color: "#e8eef6"
                            Layout.fillWidth: true; wrapMode: Text.WordWrap
                        }
                        Text {
                            visible: win.view === "installed"
                            text: "Apps you installed from the App Store. Open one to remove it."
                            font.pixelSize: 15; color: "#cfdbe9"
                        }
                        Rectangle {
                            visible: win.view === "search" && win.searchNotice !== ""
                            Layout.fillWidth: true
                            radius: 12; color: "#1fffd479"; border.width: 1; border.color: "#66ffd479"
                            implicitHeight: noticeText.implicitHeight + 24
                            Text { id: noticeText; anchors.fill: parent; anchors.margins: 12; text: win.searchNotice; wrapMode: Text.WordWrap; font.pixelSize: 15; color: "#ffe9b0" }
                        }
                        Waiting { visible: win.view.indexOf("cat:") === 0 && win.cardsFor(win.view).length === 0 }
                        Grid {
                            visible: win.view !== "home"
                            cards: win.view === "search" ? win.cardsFor("search")
                                   : win.view === "installed" ? win.cardsFor("installed")
                                   : win.view !== "home" ? win.cardsFor(win.view) : []
                        }
                        Item { Layout.preferredHeight: 16 }
                    }
                }

                // ----- one app -----
                ScrollView {
                    id: appScroll
                    contentWidth: availableWidth
                    clip: true
                    ColumnLayout {
                        width: appScroll.availableWidth - 60
                        x: 30
                        spacing: 14
                        Item { Layout.preferredHeight: 10 }
                        Waiting { visible: win.loadingApp }
                        RowLayout {
                            visible: !win.loadingApp
                            spacing: 20
                            Layout.fillWidth: true
                            Image {
                                Layout.preferredWidth: 96; Layout.preferredHeight: 96; Layout.alignment: Qt.AlignTop
                                sourceSize.width: 128; sourceSize.height: 128
                                fillMode: Image.PreserveAspectFit
                                source: win.app && win.app.icon ? "file://" + win.app.icon
                                        : "image://theme/" + ((win.app && win.app.iconName) || "application-x-executable")
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Text { text: win.app ? (win.app.name || "") : ""; font.pixelSize: 30; font.weight: Font.DemiBold; color: "#e8eef6"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                Text {
                                    text: !win.app ? "" : (win.app.developer ? "By " + win.app.developer : "") + (win.app.verified ? "   ✓ verified maker" : "")
                                    visible: text !== ""
                                    font.pixelSize: 14; color: "#9be3b0"
                                }
                                Text { text: win.app ? (win.app.about || "") : ""; font.pixelSize: 16; color: "#cfdbe9"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                RowLayout {
                                    spacing: 22; Layout.topMargin: 6
                                    ColumnLayout {
                                        visible: !!win.app && win.app.rating > 0
                                        spacing: 0
                                        Text {
                                            text: { if (!win.app) return ""; var r = Math.round(win.app.rating), s = ""; for (var i = 1; i <= 5; i++) s += i <= r ? "★" : "☆"; return s + "  " + (win.app.rating ? win.app.rating.toFixed(1) : "") }
                                            font.pixelSize: 18; color: "#ffd479"
                                        }
                                        Text { text: win.app ? (win.app.reviews || 0).toLocaleString(Qt.locale("en_US"), "f", 0) + " ratings" : ""; font.pixelSize: 12; color: "#8ea3bb" }
                                    }
                                    ColumnLayout {
                                        visible: !!win.app && !!win.app.installs
                                        spacing: 0
                                        Text { text: win.app ? (win.app.installs || "") : ""; font.pixelSize: 16; color: "#e8eef6" }
                                        Text { text: "popularity"; font.pixelSize: 12; color: "#8ea3bb" }
                                    }
                                    ColumnLayout {
                                        visible: !!win.app && !!win.app.updated
                                        spacing: 0
                                        Text { text: win.app ? (win.app.updated || "") : ""; font.pixelSize: 16; color: "#e8eef6" }
                                        Text { text: "last updated"; font.pixelSize: 12; color: "#8ea3bb" }
                                    }
                                }
                            }
                            ColumnLayout {
                                Layout.alignment: Qt.AlignTop
                                spacing: 10
                                Btn {
                                    Layout.alignment: Qt.AlignRight
                                    visible: !!win.app && !win.app.installed && !win.busyKeys[win.app.key] && !!win.app.kind
                                    text: win.app && win.app.kind === "web" ? "Go to its website" : "Install"
                                    onClicked: store.install(win.app.key)
                                }
                                Btn {
                                    Layout.alignment: Qt.AlignRight
                                    visible: !!win.app && !!win.app.installed && !win.busyKeys[win.app.key] && win.app.kind !== "maker" && win.app.kind !== "fedora"
                                    text: "Open"
                                    onClicked: store.open(win.app.key)
                                }
                                Btn {
                                    Layout.alignment: Qt.AlignRight
                                    visible: !!win.app && !!win.app.installed && !win.busyKeys[win.app.key] && win.app.kind === "flathub"
                                    ghost: true; text: "Remove"
                                    onClicked: store.remove(win.app.key)
                                }
                                Text {
                                    visible: !!win.app && !!win.busyKeys[win.app.key]
                                    text: "Working on it…\n(see its window)"
                                    horizontalAlignment: Text.AlignRight
                                    font.pixelSize: 14; color: "#ffd479"
                                }
                            }
                        }

                        // size and where it comes from
                        Rectangle {
                            visible: !win.loadingApp && !!win.app
                            Layout.fillWidth: true
                            radius: 14; color: "#0fffffff"; border.width: 1; border.color: "#14ffffff"
                            implicitHeight: facts.implicitHeight + 28
                            ColumnLayout {
                                id: facts
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 14
                                spacing: 6
                                Text {
                                    visible: text !== ""
                                    text: !win.app ? "" : [win.app.download ? "Download: " + win.app.download : "",
                                                           win.app.onDrive ? "Space it uses on the drive: " + win.app.onDrive : ""].filter(function (x) { return x }).join("     ·     ")
                                    font.pixelSize: 15; color: "#e8eef6"
                                }
                                Text { visible: !!win.app && !!win.app.shared; text: win.app ? (win.app.shared || "") : ""; font.pixelSize: 14; color: "#c3d0df"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                Text { text: win.app ? (win.app.where || "") : ""; font.pixelSize: 14; color: "#c3d0df" }
                                Text { visible: !!win.app && !!win.app.note; text: win.app ? (win.app.note || "") : ""; font.pixelSize: 14; color: "#c3d0df"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            }
                        }

                        // screenshots
                        ListView {
                            visible: !win.loadingApp && !!win.app && !!win.app.screenshots && win.app.screenshots.length > 0
                            Layout.fillWidth: true
                            Layout.preferredHeight: 300
                            orientation: ListView.Horizontal
                            spacing: 14
                            clip: true
                            model: win.app ? (win.app.screenshots || []) : []
                            delegate: Image {
                                required property string modelData
                                height: 300
                                width: implicitWidth > 0 ? implicitWidth * 300 / implicitHeight : 533
                                source: "file://" + modelData
                                fillMode: Image.PreserveAspectFit
                                asynchronous: true
                                smooth: true; mipmap: true
                            }
                            ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
                        }

                        // description
                        Text {
                            visible: !win.loadingApp && !!win.app && !!win.app.description
                            text: win.app ? (win.app.description || "") : ""
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            font.pixelSize: 15; lineHeight: 1.2; color: "#cfdbe9"
                        }
                        Item { Layout.preferredHeight: 20 }
                    }
                }
            }
        }
    }
}
