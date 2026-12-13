import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

// KantanOS Welcome: five pages in one box, Kan-chan explains each in a different outfit.
ApplicationWindow {
    id: win
    title: "Welcome to KantanOS"
    // Every page is laid out once at baseWidth x baseHeight and then scaled to fit the window,
    // so nothing hangs off the bottom on any screen (a 3440x1440 screen cut off page 1 and
    // needed scrolling, 2026-12-13). The window takes most of the screen, keeping that shape.
    readonly property int baseWidth: 1240
    readonly property int baseHeight: 960
    width: Math.round(Math.min(Screen.desktopAvailableWidth * 0.92,
                               Screen.desktopAvailableHeight * 0.88 * baseWidth / baseHeight))
    height: Math.round(width * baseHeight / baseWidth)
    minimumWidth: 640
    minimumHeight: 465
    visible: true
    color: "#0f1c2e"

    property int page: 0
    property var lists: ({})            // tag -> cards
    property var busyKeys: ({})
    readonly property var pageNames: ["👋 Welcome", "🎬 Watch & Listen", "✏️ Work & Create", "🪟 Windows programs", "💬 Meet Kan-chan"]

    function cardsFor(tag) { return lists[tag] || [] }
    function cardOf(tag, i) { var l = cardsFor(tag); return i < l.length ? l[i] : ({}) }
    function run(cmd) { store.run(JSON.stringify(cmd)) }
    function go(i) { page = Math.max(0, Math.min(4, i)) }

    Connections {
        target: store
        function onCards(tag, json) { var l = win.lists; l[tag] = JSON.parse(json); win.lists = l; win.listsChanged() }
        function onChanged(json) {
            var c = JSON.parse(json), l = win.lists
            for (var t in l) for (var i = 0; i < l[t].length; i++) if (l[t][i].key === c.key) l[t][i] = c
            win.lists = l; win.listsChanged()
        }
        function onWorking(key, on) { var b = win.busyKeys; b[key] = on; win.busyKeys = b; win.busyKeysChanged() }
    }

    Component.onCompleted: {
        store.load("media", JSON.stringify(welcomeApps.media))
        store.load("work", JSON.stringify(welcomeApps.work))
        store.load("builtin", JSON.stringify(["builtin:movie-player", "builtin:tv", "web:artcraft"]))
    }

    Shortcut { sequences: ["Right", "PgDown"]; onActivated: win.go(win.page + 1) }
    Shortcut { sequences: ["Left", "PgUp"]; onActivated: win.go(win.page - 1) }
    Shortcut { sequence: "Escape"; onActivated: win.close() }

    background: Rectangle {
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#14263d" }
            GradientStop { position: 0.55; color: "#0f1c2e" }
            GradientStop { position: 1; color: "#12304a" }
        }
    }

    // ---------- pieces used on every page ----------

    component H1: Text { font.pixelSize: 28; font.weight: Font.DemiBold; color: "#e8eef6"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    component Lead: Text { font.pixelSize: 17; lineHeight: 1.18; color: "#cfdbe9"; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.maximumWidth: 780; Layout.bottomMargin: 8 }
    component Section: Text { font.pixelSize: 13; font.letterSpacing: 1.2; font.capitalization: Font.AllUppercase; color: "#8ea3bb"; Layout.topMargin: 10 }
    component InfoCard: Rectangle {
        property string emoji: ""
        property string heading: ""
        property string body: ""
        radius: 14; color: "#0fffffff"; border.width: 1; border.color: "#14ffffff"
        Layout.fillWidth: true
        Layout.fillHeight: true
        implicitHeight: col.implicitHeight + 30
        ColumnLayout {
            id: col
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 15
            spacing: 6
            Text { visible: parent.parent.emoji !== ""; text: parent.parent.emoji; font.pixelSize: 28 }
            Text { text: parent.parent.heading; font.pixelSize: 17; font.weight: Font.DemiBold; color: "#e8eef6"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Text { text: parent.parent.body; textFormat: Text.StyledText; font.pixelSize: 15; lineHeight: 1.15; color: "#c3d0df"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        }
    }
    component Card: AppCard {
        Layout.fillWidth: true
        busy: !!win.busyKeys[app.key]
        onInstall: store.install(app.key)
        onOpen: store.open(app.key)
    }
    component Kan: Item {
        property string say: ""
        property string look: ""
        Layout.preferredWidth: 310
        Layout.fillHeight: true
        Image {
            anchors.bottom: parent.bottom
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.horizontalCenterOffset: 8
            height: Math.min(parent.height - bubble.height - 20, sourceSize.height)
            width: parent.width
            fillMode: Image.PreserveAspectFit
            verticalAlignment: Image.AlignBottom
            source: kanchanPics[parent.look] || ""
            smooth: true; mipmap: true
        }
        Rectangle {
            id: bubble
            x: 20; y: 22; width: parent.width - 30
            height: bubbleText.implicitHeight + 28
            radius: 18; color: "white"
            Text {
                id: bubbleText
                anchors.fill: parent; anchors.margins: 14
                text: parent.parent.say
                textFormat: Text.StyledText
                wrapMode: Text.WordWrap
                font.pixelSize: 16; lineHeight: 1.15; color: "#142033"; linkColor: "#0b5cad"
            }
            Rectangle {   // the bubble's tail
                width: 20; height: 20; rotation: 45; color: "white"
                x: 135; y: parent.height - 11
            }
        }
    }
    component Page: RowLayout {
        default property alias content: inner.data
        property string say: ""
        property string look: ""
        spacing: 0
        Kan { say: parent.say; look: parent.look }
        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                id: inner
                width: scroll.availableWidth - 34
                x: 6
                spacing: 12
                Item { Layout.preferredHeight: 14 }
            }
        }
    }

    // ---------- the box ----------

    Item {                                             // the whole page, scaled to the window
        id: stage
        width: win.baseWidth
        height: win.baseHeight
        scale: Math.min(win.width / win.baseWidth, win.height / win.baseHeight)
        transformOrigin: Item.TopLeft
        x: Math.round((win.width - width * scale) / 2)
        y: Math.round((win.height - height * scale) / 2)

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        RowLayout {                                    // title and tabs
            Layout.fillWidth: true
            Layout.margins: 14
            Layout.leftMargin: 22; Layout.rightMargin: 22
            spacing: 12
            Image { source: "image://theme/kantanos"; sourceSize.width: 34; sourceSize.height: 34; Layout.preferredWidth: 34; Layout.preferredHeight: 34 }
            Text { text: "Welcome to KantanOS"; font.pixelSize: 18; font.weight: Font.DemiBold; color: "#e8eef6"; Layout.rightMargin: 10; visible: win.width > 1050 }
            Repeater {
                model: win.pageNames
                delegate: Rectangle {
                    required property int index
                    required property string modelData
                    radius: 999
                    implicitWidth: tabText.implicitWidth + 26
                    implicitHeight: 34
                    color: win.page === index ? "#8ec5ff" : (tabArea.containsMouse ? "#1affffff" : "#0dffffff")
                    activeFocusOnTab: true
                    Keys.onReturnPressed: win.go(index)
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData
                    border.width: activeFocus ? 2 : 0; border.color: "#ffd479"
                    Text {
                        id: tabText
                        anchors.centerIn: parent
                        text: modelData
                        font.pixelSize: 14
                        font.weight: win.page === index ? Font.DemiBold : Font.Normal
                        color: win.page === index ? "#06121f" : "#c7d4e4"
                    }
                    MouseArea { id: tabArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.go(index) }
                }
            }
            Item { Layout.fillWidth: true }
            Text { text: (win.page + 1) + " of 5"; font.pixelSize: 13; color: "#8ea3bb" }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: "#14ffffff" }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: win.page

            // 1. WELCOME
            Page {
                look: "welcome"
                say: "Hi, I'm <b>Kan-chan</b>! \"Kantan\" means <b>easy</b> in Japanese, and that's the whole idea. Let me show you around."
                H1 { text: "A computer that's easy from day one" }
                Lead { text: "KantanOS is Linux, made for people who have never used Linux before. Many Linux systems expect you to type commands to get things done. KantanOS was built so you never have to: everything you need is a window with buttons, in plain words." }
                GridLayout {
                    columns: 3; columnSpacing: 14; rowSpacing: 14; Layout.fillWidth: true
                    InfoCard { emoji: "🖱️"; heading: "No typing commands"; body: "Installing apps, settings and fixes all happen in normal windows, just like on Windows or a Mac." }
                    InfoCard { emoji: "🔄"; heading: "Looks after itself"; body: "Updates install quietly in the background. If one ever causes trouble, the PC can go back to the version that worked." }
                    InfoCard { emoji: "🤝"; heading: "Help is built in"; body: "When something goes wrong, the Helper finds out why and explains it in plain words, with a fix you can click." }
                }
                Section { text: "Finding your way" }
                GridLayout {
                    columns: 2; columnSpacing: 14; rowSpacing: 14; Layout.fillWidth: true
                    InfoCard { heading: "📋 All your apps"; body: "Click the KantanOS button at the top left, or press the <b>⊞ Win</b> key." }
                    InfoCard { heading: "🔎 Search for anything"; body: "Press <b>⊞ Win</b> + <b>Space</b> and type an app, file or setting." }
                    InfoCard { heading: "🛍️ Get more apps"; body: "The <b>App Store</b> on the dock has thousands, with their size and star ratings shown before you install." }
                    InfoCard { heading: "⚙️ More settings and tools"; body: "Display, sound, backups and more are in <b>KantanOS Tools</b> in the app menu." }
                }
            }

            // 2. WATCH & LISTEN
            Page {
                look: "media"
                say: "Do you have movies with <b>surround sound</b>? If your TV is connected to a sound system, the Movie Player sends it the full Dolby Atmos sound!"
                H1 { text: "Watch & Listen" }
                Lead { text: "Movies, music and TV. Each app installs with one click, and you can see how big it is first." }
                Card { big: true; tag: "HOME THEATER"; app: win.cardOf("builtin", 0) }
                GridLayout {
                    columns: 2; columnSpacing: 14; rowSpacing: 14; Layout.fillWidth: true
                    Repeater { model: win.cardsFor("media"); delegate: Card { required property var modelData; app: modelData; Layout.fillHeight: true } }
                    Card { app: win.cardOf("builtin", 1); Layout.fillHeight: true }
                }
            }

            // 3. WORK & CREATE
            Page {
                look: "work"
                say: "Coming from Windows? These will feel <b>very familiar</b>, and they're all free. No subscriptions!"
                H1 { text: "Work & Create" }
                Lead { text: "Documents, photos, drawing and video. All free and open source, made to feel like the programs you already know." }
                Rectangle {
                    Layout.fillWidth: true
                    radius: 14; border.width: 1; border.color: "#5a8ec5ff"
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "#2e8ec5ff" } GradientStop { position: 1; color: "#0d8ec5ff" } }
                    implicitHeight: heroRow.implicitHeight + 32
                    RowLayout {
                        id: heroRow
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 16
                        spacing: 18
                        Text { text: "🎨"; font.pixelSize: 50; Layout.alignment: Qt.AlignTop }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 6
                            Text { text: "ArtCraft: 17 free apps from one team"; font.pixelSize: 21; font.weight: Font.DemiBold; color: "#e8eef6"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            Text { text: "Photo editing, drawing, video, PDFs, documents, spreadsheets, slides and more. One launcher installs them all and keeps them up to date."; font.pixelSize: 15; color: "#c3d0df"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            Flow {
                                Layout.fillWidth: true; spacing: 6
                                Repeater {
                                    model: ["PhotoCraft · photos", "VectorCraft · drawing", "FilmCraft · video", "PdfCraft · PDFs", "WordCraft · documents", "GridCraft · spreadsheets", "DeckCraft · slides", "+ 10 more"]
                                    delegate: Rectangle { required property string modelData; radius: 999; color: "#17ffffff"; implicitWidth: chip.implicitWidth + 20; implicitHeight: chip.implicitHeight + 8
                                        Text { id: chip; anchors.centerIn: parent; text: modelData; font.pixelSize: 13; color: "#dbe6f2" } }
                                }
                            }
                            Text { text: "Still being built: some apps are early versions."; font.pixelSize: 13; color: "#8ea3bb" }
                            Btn { text: "Get ArtCraft"; Layout.topMargin: 4; onClicked: store.install("web:artcraft") }
                        }
                    }
                }
                Section { text: "Also great" }
                GridLayout {
                    columns: 3; columnSpacing: 14; rowSpacing: 14; Layout.fillWidth: true
                    Repeater { model: win.cardsFor("work"); delegate: Card { required property var modelData; app: modelData; Layout.fillHeight: true } }
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        radius: 14; color: "#0fffffff"; border.width: 1; border.color: "#14ffffff"
                        implicitHeight: more.implicitHeight + 26
                        ColumnLayout {
                            id: more
                            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 13
                            spacing: 4
                            Text { text: "🛍️  Something else?"; font.pixelSize: 16; font.weight: Font.DemiBold; color: "#e8eef6" }
                            Text { text: "The App Store has thousands more."; font.pixelSize: 15; color: "#c3d0df"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            Btn { small: true; ghost: true; text: "Open the App Store"; Layout.topMargin: 4; onClicked: win.run(["/usr/libexec/kantanos/app-store"]) }
                        }
                    }
                }
            }

            // 4. WINDOWS PROGRAMS
            Page {
                look: "windows"
                say: "Moving from Windows? <b>Bring your favorite programs with you!</b> Most of them just work here."
                H1 { text: "Your Windows programs" }
                Lead { text: "KantanOS can run many Windows programs right on the desktop. For the few that won't, it can run real Windows quietly in the background, and those programs still open as normal windows." }
                GridLayout {
                    columns: 3; columnSpacing: 14; rowSpacing: 14; Layout.fillWidth: true
                    InfoCard { emoji: "1️⃣"; heading: "Double-click, then pick a way"; body: "Double-click the program's installer (.exe or .msi). KantanOS asks how to open it: <b>Quick start</b> or <b>Real Windows</b>. Not sure? Pick the one marked “Best choice”." }
                    InfoCard { emoji: "⚡"; heading: "Quick start (with Wine)"; body: "<b>Wine</b> is a free helper built in, so KantanOS can understand Windows programs by itself. It starts in seconds, but not every program works with it." }
                    InfoCard { emoji: "🪟"; heading: "Real Windows"; body: "A real Windows 11, hidden in the background. Set it up <b>once</b> with your own license. After that almost every program works, opens as a normal window and appears in your app menu." }
                }
                InfoCard { Layout.fillHeight: false; body: "💡  If a program doesn't work right with Quick start, double-click its installer again and pick Real Windows. You can also right-click it and choose “Open this Windows program”.<br>⚠️  Games with anti-cheat protection (some online shooters, for example) need a PC that runs Windows itself." }
                RowLayout {
                    spacing: 12; Layout.topMargin: 4
                    Btn { text: "Set up Windows programs"; onClicked: win.run(["kantan-windows", "vm", "setup"]) }
                    Btn { ghost: true; text: "Open my Downloads folder"; onClicked: win.run(["xdg-open", downloadsDir]) }
                }
            }

            // 5. MEET KAN-CHAN
            Page {
                look: "helper"
                say: "If anything ever feels wrong, just ask me. I'll find out what happened and <b>help you fix it</b>, no typing commands!"
                H1 { text: "Meet Kan-chan, your PC companion" }
                Lead { text: "Kan-chan lives on this PC. You can talk to her or type to her, and she helps with both the computer and everyday life. Everything you tell her stays on this PC." }
                GridLayout {
                    columns: 2; columnSpacing: 14; rowSpacing: 14; Layout.fillWidth: true
                    InfoCard { emoji: "🩺"; heading: "Fixes problems"; body: "No sound? Top bar gone? Tell her, and the Helper checks what's wrong, explains it in plain words and offers a fix. Nothing changes until you say yes." }
                    InfoCard { emoji: "💬"; heading: "Chat any time"; body: "Press <b>⊞ Win</b> + <b>K</b> from anywhere and just talk. Press it again when you're done." }
                    InfoCard { emoji: "🍳"; heading: "Recipes"; body: "\"What can I make with chicken and rice?\" She suggests a dish and can save the full recipe to your Recipe book." }
                    InfoCard { emoji: "📝"; heading: "Remembers for you"; body: "Notes, appointments and reminders. She can read your email out loud, too. See or delete what she remembers any time." }
                }
                RowLayout {
                    spacing: 12; Layout.topMargin: 6
                    Btn { text: "Say hello to Kan-chan"; onClicked: win.run(["/usr/libexec/kantanos/kanchan", "--enable"]) }
                    Btn { ghost: true; text: "Open the Helper"; onClicked: win.run(["/usr/libexec/kantanos/helper"]) }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: "#14ffffff" }
        RowLayout {                                    // footer
            Layout.fillWidth: true
            Layout.margins: 12; Layout.leftMargin: 22; Layout.rightMargin: 22
            Text { text: "Open this again any time from the app menu: <b>Welcome</b>"; textFormat: Text.StyledText; font.pixelSize: 14; color: "#8ea3bb" }
            Item { Layout.fillWidth: true }
            Btn { ghost: true; text: "Back"; enabled: win.page > 0; onClicked: win.go(win.page - 1) }
            Btn { text: win.page === 4 ? "Done" : "Next"; onClicked: win.page === 4 ? win.close() : win.go(win.page + 1) }
        }
    }
    }
}
