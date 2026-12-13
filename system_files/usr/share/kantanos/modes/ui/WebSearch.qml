// KantanOS Start Screen, "Add shortcut": a web search inside the panel. The person clicks the
// result they want, looks at the page, and presses "Use this page": no copying and pasting
// addresses between the browser and the Start Screen.
import QtQuick
import QtQuick.Controls
import QtWebEngine

Item {
    id: search
    property string query: ""
    property real u: 1
    property color ink: "white"
    property color accent: "#3daee9"
    property var text: ({})
    signal picked(string url, string title)
    signal closed()

    readonly property bool onResults: view.url.toString().indexOf("duckduckgo.com") >= 0
    function start(q) {
        query = q
        view.url = "https://duckduckgo.com/?ia=web&kp=1&q=" + encodeURIComponent(q)
    }

    Row {
        id: bar
        width: parent.width
        spacing: 12 * search.u
        Button { id: backButton; text: "← " + (search.text.back || "Back"); font.pixelSize: 17 * search.u
                 enabled: view.canGoBack; onClicked: view.goBack() }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - backButton.width - useButton.width - closeButton.width - 3 * parent.spacing
            text: search.onResults ? (search.text.searchNote || "") : view.url.toString()
            color: search.onResults ? search.ink : search.accent
            opacity: search.onResults ? 0.7 : 1
            font.pixelSize: 15 * search.u
            elide: Text.ElideMiddle
        }
        Button { id: useButton; text: search.text.usePage || "Use this page"; font.pixelSize: 17 * search.u
                 highlighted: true; enabled: !search.onResults && !view.loading
                 onClicked: search.picked(view.url.toString(), view.title) }
        Button { id: closeButton; text: "✕"; font.pixelSize: 17 * search.u; onClicked: search.closed() }
    }
    Rectangle {
        anchors { top: bar.bottom; topMargin: 10 * search.u; left: parent.left; right: parent.right; bottom: parent.bottom }
        radius: 12 * search.u; clip: true; color: "white"
        WebEngineView {
            id: view
            anchors.fill: parent
            anchors.margins: 2
            audioMuted: false
            // links that would open a new window open right here instead
            onNewWindowRequested: (request) => { view.url = request.requestedUrl }
            onFeaturePermissionRequested: (origin, feature) => grantFeaturePermission(origin, feature, false)
        }
        BusyIndicator { anchors.centerIn: parent; running: view.loading && view.loadProgress < 30
                        width: 56 * search.u; height: width }
    }
}
