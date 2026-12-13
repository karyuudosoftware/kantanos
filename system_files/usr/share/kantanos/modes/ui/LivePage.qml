// KantanOS Start Screen: a web page (a YouTube live stream, a park's webcam page) shown live
// inside a tile, muted. Clicks go to the tile (to open it full screen), not to the page.
import QtQuick
import QtWebEngine

Item {
    id: live
    property string kind: "page"
    property string url: ""
    property bool failed: false
    clip: true
    WebEngineView {
        id: view
        // laid out at a normal window size, then shrunk to the tile, so pages show as a whole
        width: Math.max(live.width, 1280); height: width * live.height / Math.max(1, live.width)
        scale: live.width / width
        transformOrigin: Item.TopLeft
        // YouTube's player refuses to start when opened on its own ("configuration error"), so it
        // goes inside a small page, the way websites embed it; other pages load as they are.
        readonly property bool embedded: /youtube(-nocookie)?\.com\/embed\//.test(live.url)
        Component.onCompleted: {
            if (embedded)
                loadHtml("<html><body style='margin:0;background:#000;overflow:hidden'>"
                         + "<iframe src='" + live.url + "' style='border:0;width:100vw;height:100vh'"
                         + " allow='autoplay; encrypted-media; picture-in-picture'></iframe></body></html>",
                         "https://start.kantanos.invalid/")
            else
                url = live.url
        }
        audioMuted: true
        settings.playbackRequiresUserGesture: false
        settings.showScrollBars: false
        onLoadingChanged: (request) => {
            if (request.status === WebEngineView.LoadFailedStatus) live.failed = true
            else if (request.status === WebEngineView.LoadSucceededStatus) live.failed = false
        }
        onNewWindowRequested: (request) => {}             // pop-ups and new windows: ignored
        onFeaturePermissionRequested: (origin, feature) => grantFeaturePermission(origin, feature, false)
    }
}
