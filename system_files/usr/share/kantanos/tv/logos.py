"""KantanIPTV: channel logos, downloaded once and kept on this PC.

The lineup only knows each logo's address (lineup.py). The first time a channel is drawn its
logo is fetched in the background, made small and saved as a PNG in the cache folder; after
that it comes from the disk, with or without the internet. A logo that can't be had is left
alone for a few days; a saved one is looked at again after a month, and kept if that fails.
Only channels that are actually shown get their logo fetched.
"""
import collections
import hashlib
import os
import tempfile
import threading
import time
import urllib.request

from PySide6.QtCore import QBuffer, QObject, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QImageReader, QPixmap

import lineup

BOX = QSize(256, 128)           # saved size: plenty for a guide row on a 4K TV
KEEP = 30 * 86400               # look for a newer logo after a month
RETRY = 3 * 86400               # one that failed: try again after a few days
MAX_BYTES = 3 * 1024 * 1024
WAITING = 300                   # at most this many waiting; the oldest requests are dropped
LIGHT_CHIP, DARK_CHIP = QColor(236, 240, 246), QColor(44, 52, 68)


def folder():
    return os.path.join(lineup.CACHE, "logos")


def path_for(url):
    return os.path.join(folder(), hashlib.sha1(url.encode()).hexdigest()[:20] + ".png")


def _sniff_format(data):
    """Identify standard web image formats from magic bytes so Qt never probes exotic plugins (like kimg_raw) on HTML 404s."""
    head = bytes(data[:64])
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return b"png"
    if head.startswith(b"\xff\xd8\xff"):
        return b"jpeg"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return b"webp"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return b"gif"
    if head.startswith(b"BM"):
        return b"bmp"
    if head.startswith(b"\x00\x00\x01\x00"):
        return b"ico"
    if len(head) >= 12 and head[4:8] == b"ftyp" and head[8:12] in (b"avif", b"avis", b"mif1"):
        return b"avif"
    low = head.lstrip().lower()
    if low.startswith(b"<svg") or (low.startswith(b"<?xml") and b"<svg" in bytes(data[:512]).lower()):
        return b"svg"
    return b""


def shrink(data):
    """Picture bytes (PNG, JPEG, WebP, SVG, ...) -> a QImage that fits BOX, or None.

    Decodes via a temp file path (pure C++ QFile inside QImageReader) with an explicit sniffed format
    rather than a Python-wrapped QBuffer, preventing Qt imageformat plugins from re-entering Shiboken
    or probing unrelated plugins while holding Qt's global image-handler mutex.
    """
    if not data:
        return None
    fmt = _sniff_format(data)
    if not fmt:
        return None
    fd, tmp_path = tempfile.mkstemp(prefix="kantan_logo_")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        reader = QImageReader(tmp_path, fmt)
        size = reader.size()
        if size.isValid() and (size.width() > BOX.width() or size.height() > BOX.height() or fmt == b"svg"):
            reader.setScaledSize(size.scaled(BOX, Qt.AspectRatioMode.KeepAspectRatio))
        img = reader.read()
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    if img.isNull():
        return None
    if img.width() > BOX.width() or img.height() > BOX.height():
        img = img.scaled(BOX, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return img


def is_light(img):
    """True for a logo that is mostly white or pale, which needs a dark background to be seen."""
    small = img.convertToFormat(QImage.Format.Format_ARGB32).scaled(12, 12)
    total = n = 0
    for y in range(small.height()):
        for x in range(small.width()):
            c = small.pixelColor(x, y)
            if c.alpha() > 60:
                total += 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
                n += 1
    return n > 0 and total / n > 185


class Logos(QObject):
    """logos.get(address) gives (picture, is it a pale logo) at once when the logo is on this
    PC, else None, and `ready` says when it has arrived."""
    ready = Signal(str)

    def __init__(self, parent=None, workers=4, download=True):
        super().__init__(parent)
        self.mem = {}                           # address -> (QPixmap, light) or None (no logo to be had)
        self.asked = set()
        self.queue = collections.deque()
        self.wake = threading.Condition()
        self.download = download
        self.threads = []
        self.workers = workers

    def get(self, url):
        if not url or not lineup.is_link(url):
            return None
        if url in self.mem:
            return self.mem[url]
        path = path_for(url)
        try:
            st = os.stat(path)
        except OSError:
            st = None
        hit = None
        if st and st.st_size:
            img = QImage(path)
            if not img.isNull():
                hit = (QPixmap.fromImage(img), is_light(img))
        age = time.time() - st.st_mtime if st else None
        if st is None or age > (KEEP if hit else RETRY):
            self.ask(url)
            if hit is None:
                return None                     # not remembered yet: `ready` brings it
        self.mem[url] = hit
        return hit

    def ask(self, url):
        if not self.download or url in self.asked:
            return
        self.asked.add(url)
        with self.wake:
            self.queue.append(url)              # the newest request is served first: it's on screen now
            while len(self.queue) > WAITING:
                self.asked.discard(self.queue.popleft())
            self.wake.notify()
        while len(self.threads) < self.workers:
            t = threading.Thread(target=self.work, daemon=True)
            self.threads.append(t)
            t.start()

    def work(self):
        while True:
            with self.wake:
                while not self.queue:
                    self.wake.wait()
                url = self.queue.pop()
            try:
                self.fetch(url)
            except Exception:                   # noqa: BLE001 - a logo is never worth a crash
                pass
            try:
                self.ready.emit(url)
            except RuntimeError:
                return

    def fetch(self, url):
        path = path_for(url)
        os.makedirs(folder(), exist_ok=True)
        img = None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": lineup.UA, "Accept": "image/*"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read(MAX_BYTES + 1)
            if len(data) <= MAX_BYTES:
                img = shrink(data)
        except (OSError, ValueError):
            pass
        if img is not None and img.save(path + ".tmp", "PNG"):
            os.replace(path + ".tmp", path)
        elif os.path.exists(path) and os.path.getsize(path):
            os.utime(path)                      # keep the logo we have; look again in a month
        else:
            open(path, "wb").close()            # an empty file: "tried, nothing there"
        self.mem.pop(url, None)

def draw(p, rect, hit, radius=6):
    """Draws a logo inside rect on a rounded chip: light behind dark or coloured logos, dark
    behind pale ones, so every logo can be seen on the dark guide."""
    pix, light = hit
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(DARK_CHIP if light else LIGHT_CHIP)
    p.drawRoundedRect(rect, radius, radius)
    room = rect.adjusted(5, 4, -5, -4)
    size = pix.size().scaled(room.size(), Qt.AspectRatioMode.KeepAspectRatio)
    p.setRenderHint(p.RenderHint.SmoothPixmapTransform)
    p.drawPixmap(room.x() + (room.width() - size.width()) // 2, room.y() + (room.height() - size.height()) // 2,
                 size.width(), size.height(), pix)
    p.restore()


def chip(hit, w, h):
    """The same chip as a picture, for labels and lists."""
    from PySide6.QtGui import QPainter
    out = QPixmap(w, h)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw(p, out.rect(), hit)
    p.end()
    return out


def self_test():
    """No network: a made-up logo goes through the same shrinking, saving and reading back."""
    import tempfile
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])
    lineup.CACHE = tempfile.mkdtemp()
    for colour, light in ((QColor(250, 250, 250), True), (QColor(20, 60, 160), False)):
        src = QImage(900, 300, QImage.Format.Format_ARGB32)
        src.fill(colour)
        buf = QBuffer()
        buf.open(QBuffer.OpenModeFlag.WriteOnly)
        src.save(buf, "PNG")
        img = shrink(bytes(buf.data()))
        assert (img.width(), img.height()) == (256, 85), img.size()
        url = f"http://logo.invalid/{colour.name()}.png"
        os.makedirs(folder(), exist_ok=True)
        assert img.save(path_for(url), "PNG")
        lg = Logos(download=False)
        pix, was_light = lg.get(url)
        assert not pix.isNull() and was_light is light
        assert chip((pix, was_light), 96, 54).width() == 96
    assert shrink(b"not a picture") is None
    lg = Logos(download=False)
    assert lg.get("") is None and lg.get("n.png") is None and lg.get("http://logo.invalid/none.png") is None
    open(path_for("http://logo.invalid/none.png"), "wb").close()          # "tried, nothing there"
    assert lg.get("http://logo.invalid/none.png") is None and "http://logo.invalid/none.png" in lg.mem
    del app
    print("logos self-test ok")


if __name__ == "__main__":
    self_test()
