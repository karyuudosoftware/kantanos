// KantanOS Start Screen: a live picture inside a tile, without sound. "video" plays a stream
// or camera (RTSP, HLS .m3u8, MJPEG, a video file) through Qt Multimedia; "image" shows a
// camera snapshot and fetches it again every few seconds. Web pages use LivePage.qml.
import QtQuick
import QtMultimedia

Item {
    id: live
    property string kind: "video"
    property string url: ""
    property bool failed: player.error !== MediaPlayer.NoError || (kind === "image" && shotA.status === Image.Error && shown.status !== Image.Ready)

    // ---- a stream or camera ----
    MediaPlayer {
        id: player
        source: live.kind === "video" ? live.url : ""
        videoOutput: video
        audioOutput: AudioOutput { muted: true; volume: 0 }
        loops: MediaPlayer.Infinite
        Component.onCompleted: if (live.kind === "video") play()
        // a camera that drops out: try again every 20 seconds
        onErrorOccurred: retry.restart()
    }
    Timer { id: retry; interval: 20000; onTriggered: { player.stop(); player.play() } }
    VideoOutput {
        id: video
        anchors.fill: parent
        visible: live.kind === "video"
        fillMode: VideoOutput.PreserveAspectCrop
    }

    // ---- a snapshot, fetched again every 10 seconds; the last good picture stays up meanwhile.
    // (The address is fetched as it is: some camera servers refuse anything added to it.)
    Image {
        id: shown
        anchors.fill: parent
        visible: live.kind === "image"
        fillMode: Image.PreserveAspectCrop
    }
    Image {
        id: shotA
        visible: false
        source: live.kind === "image" ? live.url : ""
        cache: false; asynchronous: true
        onStatusChanged: if (status === Image.Ready) shown.source = shotA.source
    }
    Timer {
        interval: 10000; running: live.kind === "image"; repeat: true
        onTriggered: { shotA.source = ""; shotA.source = live.url }
    }
}
