import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

// KantanOS Welcome: five pages in one box, Kan-chan explains each in a different outfit.
//
// Sizes: every font, gap and picture size is worked out from the window's size (win.u, via
// win.s()), so text is drawn at its real size and stays sharp on any screen. Nothing is
// stretched as a picture: the 2026-12-13 version laid the page out at 1240x960 and scaled it
// up, which made the text fuzzy on a 3440x1440 screen. No glow, shadow, blur or see-through
// layer touches text or Kan-chan; only the background has a gradient, and it is fully opaque.
ApplicationWindow {
    id: win
    title: "Welcome to KantanOS"
    // Most of the screen, but not stretched wide on an ultrawide one.
    width: Math.round(Math.min(Screen.desktopAvailableWidth * 0.9, Screen.desktopAvailableHeight * 0.86 * 1.45))
    height: Math.round(Screen.desktopAvailableHeight * 0.86)
    minimumWidth: 1000
    minimumHeight: 640
    visible: true
    color: "#0f1c2e"

    // The size step: 1 at 1240x900, bigger on bigger windows, never too small to read.
    readonly property real u: Math.max(0.78, Math.min(2.2, Math.min(width / 1240, height / 900)))
    function s(px) { return Math.round(px * u) }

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

    background: Rectangle {                           // opaque: nothing shows through
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#14263d" }
            GradientStop { position: 0.55; color: "#0f1c2e" }
            GradientStop { position: 1; color: "#12304a" }
        }
    }

    // ---------- pieces used on every page ----------

    component H1: Text { font.pixelSize: win.s(30); font.weight: Font.DemiBold; color: "#e8eef6"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    component Lead: Text { font.pixelSize: win.s(18); lineHeight: 1.18; color: "#cfdbe9"; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.maximumWidth: win.s(820); Layout.bottomMargin: win.s(8) }
    component Section: Text { font.pixelSize: win.s(13); font.letterSpacing: 1.2; font.capitalization: Font.AllUppercase; color: "#8ea3bb"; Layout.topMargin: win.s(10) }
    component InfoCard: Rectangle {
        property string emoji: ""
        property string heading: ""
        property string body: ""
        radius: win.s(14); color: "#15243a"; border.width: 1; border.color: "#24364f"
        Layout.fillWidth: true
        Layout.fillHeight: true
        implicitHeight: col.implicitHeight + win.s(32)
        ColumnLayout {
            id: col
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: win.s(16)
            spacing: win.s(6)
            Text { visible: parent.parent.emoji !== ""; text: parent.parent.emoji; font.pixelSize: win.s(28) }
            Text { text: parent.parent.heading; font.pixelSize: win.s(18); font.weight: Font.DemiBold; color: "#e8eef6"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Text { text: parent.parent.body; textFormat: Text.StyledText; font.pixelSize: win.s(15); lineHeight: 1.15; color: "#c3d0df"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        }
    }
    component Card: AppCard {
        Layout.fillWidth: true
        busy: !!win.busyKeys[app.key]
        onInstall: store.install(app.key)
        onOpen: store.open(app.key)
    }
    // Kan-chan with her speech bubble right above her head, as one group in the middle of the
    // column (the bubble used to be pinned to the top and her to the bottom, so on a tall
    // window the bubble's tail pointed at empty space). She is drawn last, at full strength,
    // with nothing laid over her.
    component Kan: Item {
        id: kan
        property string say: ""
        property string look: ""
        Layout.preferredWidth: win.s(330)
        Layout.fillHeight: true
        readonly property int picHeight: Math.max(win.s(200), Math.min(height - bubble.height - win.s(44), win.s(640)))
        Column {
            id: group
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left; anchors.right: parent.right
            spacing: win.s(14)
            Rectangle {
                id: bubble
                x: win.s(18); width: parent.width - win.s(30)
                height: bubbleText.implicitHeight + win.s(28)
                radius: win.s(18); color: "white"
                Text {
                    id: bubbleText
                    anchors.fill: parent; anchors.margins: win.s(14)
                    text: kan.say
                    textFormat: Text.StyledText
                    wrapMode: Text.WordWrap
                    font.pixelSize: win.s(17); lineHeight: 1.15; color: "#142033"; linkColor: "#0b5cad"
                }
                Rectangle {   // the bubble's tail, pointing down at her head
                    width: win.s(20); height: width; rotation: 45; color: "white"
                    x: parent.width / 2 - width / 2; y: parent.height - width / 2 - 1
                }
            }
            Image {
                id: pic
                width: parent.width
                height: kan.picHeight
                fillMode: Image.PreserveAspectFit
                horizontalAlignment: Image.AlignHCenter
                verticalAlignment: Image.AlignTop
                source: kanchanPics[kan.look] || ""
                // decoded at the size it is shown (one smooth resize), not shrunk on the GPU
                sourceSize.height: Math.round(height * Screen.devicePixelRatio)
                smooth: true
                opacity: 1
            }
        }
    }
    component Page: RowLayout {
        id: pg
        default property alias content: inner.data
        property string say: ""
        property string look: ""
        spacing: 0
        Kan { say: pg.say; look: pg.look }
        Flickable {                                    // only scrolls on a very small window
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: Math.max(inner.implicitHeight + win.s(28), height)
            boundsBehavior: Flickable.StopAtBounds
            clip: true
            ScrollBar.vertical: ScrollBar { policy: scroll.contentHeight > scroll.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
            ColumnLayout {
                id: inner
                width: Math.min(scroll.width - win.s(34), win.s(1320))   // lines stay readable on a wide screen
                x: win.s(6)
                // in the middle of the page when there's room, so no empty band under the cards
                y: Math.max(win.s(14), Math.round((scroll.height - implicitHeight) / 2))
                spacing: win.s(14)
            }
        }
    }

    // ---------- the box ----------

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        RowLayout {                                    // title and tabs
            Layout.fillWidth: true
            Layout.margins: win.s(14)
            Layout.leftMargin: win.s(22); Layout.rightMargin: win.s(22)
            spacing: win.s(12)
            Image { source: "image://theme/kantanos"; sourceSize.width: win.s(36) * Screen.devicePixelRatio; sourceSize.height: sourceSize.width; Layout.preferredWidth: win.s(36); Layout.preferredHeight: win.s(36) }
            Text { text: "Welcome to KantanOS"; font.pixelSize: win.s(19); font.weight: Font.DemiBold; color: "#e8eef6"; Layout.rightMargin: win.s(10); visible: win.width >= 1400 }
            Repeater {
                model: win.pageNames
                delegate: Rectangle {
                    required property int index
                    required property string modelData
                    radius: height / 2
                    implicitWidth: tabText.implicitWidth + win.s(26)
                    implicitHeight: win.s(36)
                    color: win.page === index ? "#8ec5ff" : (tabArea.containsMouse ? "#22344d" : "#18283e")
                    activeFocusOnTab: true
                    Keys.onReturnPressed: win.go(index)
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData
                    border.width: activeFocus ? 2 : 0; border.color: "#ffd479"
                    Text {
                        id: tabText
                        anchors.centerIn: parent
                        text: modelData
                        font.pixelSize: win.s(15)
                        font.weight: win.page === index ? Font.DemiBold : Font.Normal
                        color: win.page === index ? "#06121f" : "#c7d4e4"
                    }
                    MouseArea { id: tabArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.go(index) }
                }
            }
            Item { Layout.fillWidth: true }
            Text { text: (win.page + 1) + " of 5"; font.pixelSize: win.s(14); color: "#8ea3bb" }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: "#22344d" }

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
                    columns: 3; columnSpacing: win.s(14); rowSpacing: win.s(14); Layout.fillWidth: true
                    InfoCard { emoji: "🖱️"; heading: "No typing commands"; body: "Installing apps, settings and fixes all happen in normal windows, just like on Windows or a Mac." }
                    InfoCard { emoji: "🔄"; heading: "Looks after itself"; body: "Updates install quietly in the background. If one ever causes trouble, the PC can go back to the version that worked." }
                    InfoCard { emoji: "🤝"; heading: "Help is built in"; body: "When something goes wrong, the Helper finds out why and explains it in plain words, with a fix you can click." }
                }
                Section { text: "Finding your way" }
                GridLayout {
                    columns: 2; columnSpacing: win.s(14); rowSpacing: win.s(14); Layout.fillWidth: true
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
                Card { big: true; u: win.u; tag: "HOME THEATER"; app: win.cardOf("builtin", 0) }
                GridLayout {
                    columns: 2; columnSpacing: win.s(14); rowSpacing: win.s(14); Layout.fillWidth: true
                    Repeater { model: win.cardsFor("media"); delegate: Card { u: win.u; required property var modelData; app: modelData; Layout.fillHeight: true } }
                    Card { u: win.u; app: win.cardOf("builtin", 1); Layout.fillHeight: true }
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
                    radius: win.s(14); border.width: 1; border.color: "#5a8ec5ff"
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "#2e8ec5ff" } GradientStop { position: 1; color: "#0d8ec5ff" } }
                    implicitHeight: heroRow.implicitHeight + win.s(32)
                    RowLayout {
                        id: heroRow
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: win.s(16)
                        spacing: win.s(18)
                        Text { text: "🎨"; font.pixelSize: win.s(50); Layout.alignment: Qt.AlignTop }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: win.s(6)
                            Text { text: "ArtCraft: 17 free apps from one team"; font.pixelSize: win.s(21); font.weight: Font.DemiBold; color: "#e8eef6"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            Text { text: "Photo editing, drawing, video, PDFs, documents, spreadsheets, slides and more. One launcher installs them all and keeps them up to date."; font.pixelSize: win.s(15); color: "#c3d0df"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            Flow {
                                Layout.fillWidth: true; spacing: win.s(6)
                                Repeater {
                                    model: ["PhotoCraft · photos", "VectorCraft · drawing", "FilmCraft · video", "PdfCraft · PDFs", "WordCraft · documents", "GridCraft · spreadsheets", "DeckCraft · slides", "+ 10 more"]
                                    delegate: Rectangle { required property string modelData; radius: win.s(999); color: "#17ffffff"; implicitWidth: chip.implicitWidth + win.s(20); implicitHeight: chip.implicitHeight + win.s(8)
                                        Text { id: chip; anchors.centerIn: parent; text: modelData; font.pixelSize: win.s(13); color: "#dbe6f2" } }
                                }
                            }
                            Text { text: "Still being built: some apps are early versions."; font.pixelSize: win.s(13); color: "#8ea3bb" }
                            Btn { u: win.u; text: "Get ArtCraft"; Layout.topMargin: win.s(4); onClicked: store.install("web:artcraft") }
                        }
                    }
                }
                Section { text: "Also great" }
                GridLayout {
                    columns: 3; columnSpacing: win.s(14); rowSpacing: win.s(14); Layout.fillWidth: true
                    Repeater { model: win.cardsFor("work"); delegate: Card { u: win.u; required property var modelData; app: modelData; Layout.fillHeight: true } }
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        radius: win.s(14); color: "#0fffffff"; border.width: 1; border.color: "#14ffffff"
                        implicitHeight: more.implicitHeight + win.s(26)
                        ColumnLayout {
                            id: more
                            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: win.s(13)
                            spacing: win.s(4)
                            Text { text: "🛍️  Something else?"; font.pixelSize: win.s(16); font.weight: Font.DemiBold; color: "#e8eef6" }
                            Text { text: "The App Store has thousands more."; font.pixelSize: win.s(15); color: "#c3d0df"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            Btn { u: win.u; small: true; ghost: true; text: "Open the App Store"; Layout.topMargin: win.s(4); onClicked: win.run(["/usr/libexec/kantanos/app-store"]) }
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
                    columns: 3; columnSpacing: win.s(14); rowSpacing: win.s(14); Layout.fillWidth: true
                    InfoCard { emoji: "1️⃣"; heading: "Double-click, then pick a way"; body: "Double-click the program's installer (.exe or .msi). KantanOS asks how to open it: <b>Quick start</b> or <b>Real Windows</b>. Not sure? Pick the one marked “Best choice”." }
                    InfoCard { emoji: "⚡"; heading: "Quick start (with Wine)"; body: "<b>Wine</b> is a free helper built in, so KantanOS can understand Windows programs by itself. It starts in seconds, but not every program works with it." }
                    InfoCard { emoji: "🪟"; heading: "Real Windows"; body: "A real Windows 11, hidden in the background. Set it up <b>once</b> with your own license. After that almost every program works, opens as a normal window and appears in your app menu." }
                }
                InfoCard { Layout.fillHeight: false; body: "💡  If a program doesn't work right with Quick start, double-click its installer again and pick Real Windows. You can also right-click it and choose “Open this Windows program”.<br>⚠️  Games with anti-cheat protection (some online shooters, for example) need a PC that runs Windows itself." }
                RowLayout {
                    spacing: win.s(12); Layout.topMargin: win.s(4)
                    Btn { u: win.u; text: "Set up Windows programs"; onClicked: win.run(["kantan-windows", "vm", "setup"]) }
                    Btn { u: win.u; ghost: true; text: "Open my Downloads folder"; onClicked: win.run(["xdg-open", downloadsDir]) }
                }
            }

            // 5. MEET KAN-CHAN
            Page {
                look: "helper"
                say: "If anything ever feels wrong, just ask me. I'll find out what happened and <b>help you fix it</b>, no typing commands!"
                H1 { text: "Meet Kan-chan, your PC companion" }
                Lead { text: "Kan-chan lives on this PC. You can talk to her or type to her, and she helps with both the computer and everyday life. Everything you tell her stays on this PC." }
                GridLayout {
                    columns: 2; columnSpacing: win.s(14); rowSpacing: win.s(14); Layout.fillWidth: true
                    InfoCard { emoji: "🩺"; heading: "Fixes problems"; body: "No sound? Top bar gone? Tell her, and the Helper checks what's wrong, explains it in plain words and offers a fix. Nothing changes until you say yes." }
                    InfoCard { emoji: "💬"; heading: "Chat any time"; body: "Press <b>⊞ Win</b> + <b>K</b> from anywhere and just talk. Press it again when you're done." }
                    InfoCard { emoji: "🍳"; heading: "Recipes"; body: "\"What can I make with chicken and rice?\" She suggests a dish and can save the full recipe to your Recipe book." }
                    InfoCard { emoji: "📝"; heading: "Remembers for you"; body: "Notes, appointments and reminders. She can read your email out loud, too. See or delete what she remembers any time." }
                }
                RowLayout {
                    spacing: win.s(12); Layout.topMargin: win.s(6)
                    Btn { u: win.u; text: "Say hello to Kan-chan"; onClicked: win.run(["/usr/libexec/kantanos/kanchan", "--enable"]) }
                    Btn { u: win.u; ghost: true; text: "Open the Helper"; onClicked: win.run(["/usr/libexec/kantanos/helper"]) }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: "#22344d" }
        RowLayout {                                    // footer
            Layout.fillWidth: true
            Layout.margins: win.s(14); Layout.leftMargin: win.s(22); Layout.rightMargin: win.s(22)
            spacing: win.s(12)
            Text { text: "Open this again any time from the app menu: <b>Welcome</b>"; textFormat: Text.StyledText; font.pixelSize: win.s(14); color: "#8ea3bb" }
            Item { Layout.fillWidth: true }
            // Back only where there is somewhere to go back to
            Btn { u: win.u; ghost: true; text: "Back"; visible: win.page > 0; onClicked: win.go(win.page - 1) }
            // Next: the main button on every page (solid, dark label), not the palest one
            Btn { u: win.u; primary: true; text: win.page === 4 ? "Done" : "Next  →"; onClicked: win.page === 4 ? win.close() : win.go(win.page + 1) }
        }
    }
}
