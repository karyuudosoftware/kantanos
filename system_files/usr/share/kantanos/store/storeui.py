"""KantanOS App Store and Welcome: the part between the windows (QML) and storelib.

Everything slow (the internet, flatpak, Fedora's library) runs in background threads; results
come back to the window as signals carrying JSON.
"""
import json
import os
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QImage

import storelib as S

_pool = ThreadPoolExecutor(max_workers=8)


class Store(QObject):
    cards = Signal(str, str)         # (tag, JSON list of cards) for a shelf, a category, search results
    detail = Signal(str)             # JSON card with everything, for the app page
    changed = Signal(str)            # JSON card of an app that was just installed or removed
    notice = Signal(str, str)        # (tag, text) e.g. "this is a Windows program"
    working = Signal(str, bool)      # (key, busy) while its install window is open

    def __init__(self):
        super().__init__()
        self._search_id = 0

    # ----- lists -----

    def _send(self, tag, keys):
        found = list(_pool.map(lambda k: _safe_card(k), keys))
        self.cards.emit(tag, json.dumps([c for c in found if c]))

    def _send_soon(self, tag, keys, me, first=24):
        """A long result list: the first ones straight away, then all of them (each card fetches
        its sizes and ratings, which takes a few seconds for 60 the first time)."""
        if len(keys) > first:
            self._send(tag, keys[:first])
        if me == self._search_id:
            self._send(tag, keys)

    def _bg(self, fn, *args):
        threading.Thread(target=fn, args=args, daemon=True).start()

    @Slot(str, str)
    def load(self, tag, keys_json):
        """Cards for these catalog keys (a shelf, a Welcome tab)."""
        self._bg(self._send, tag, json.loads(keys_json))

    @Slot(str)
    def shelves(self, tag_prefix):
        """Every shelf in the catalog: (prefix+index, cards)."""
        def work():
            for i, shelf in enumerate(S.CATALOG["shelves"]):
                self._send(f"{tag_prefix}{i}", shelf["apps"])
        self._bg(work)

    @Slot(result=str)
    def shelfTitles(self):
        return json.dumps([s["title"] for s in S.CATALOG["shelves"]])

    @Slot(result=str)
    def categories(self):
        return json.dumps(S.CATALOG["categories"])

    @Slot(str)
    def category(self, cat_id):
        self._bg(lambda: self._send(f"cat:{cat_id}", S.category(cat_id)))

    @Slot()
    def popular(self):
        self._bg(lambda: self._send("popular", S.popular(18)))

    @Slot()
    def installed(self):
        self._bg(lambda: self._send("installed", S.installed_list()))

    @Slot(str, result=str)
    def search(self, query):
        """Returns the tag its results and notices will carry (newer searches get new tags)."""
        self._search_id += 1
        me = self._search_id
        tag = f"search:{me}"

        def work():
            win = S.windows_only(query)
            if win:
                # its maker has no version for KantanOS: our picks first, then everything the
                # search finds (apps made by other people that open it, or do the same job)
                name, alts = win
                self.notice.emit(tag, f"{name}'s maker doesn't make a version for KantanOS. The first apps here are "
                                           "our picks that do the same job; more from other people follow. (To try the "
                                           "Windows version anyway: download its installer and double-click it.)")
                self._send(tag, alts)
                keys = S.search(query)
                if me == self._search_id:
                    self._send_soon(tag, alts + [k for k in keys if k not in alts], me)
                return
            keys = S.search(query)
            if me != self._search_id:
                return
            self._send_soon(tag, keys, me)
            if not S.close_match(query, keys):
                self.notice.emit(tag, "Still looking in Fedora's library… (this can take a minute)")
                more = S.fedora_search(query)
                if me != self._search_id:
                    return
                if more:
                    self.notice.emit(tag, "")
                    q = query.strip().lower()
                    exact = [k for k in more if k.split(":", 1)[1].lower() == q]
                    self._send(tag, exact + keys + [k for k in more if k not in exact])
                elif keys:
                    self.notice.emit(tag, "")
                elif S.offline():
                    self.notice.emit(tag, "The App Store can't look right now: the internet connection didn't "
                                          "answer. Check you're online, then search again.")
                else:
                    self.notice.emit(tag, f"Nothing called \"{query}\" was found. Check the spelling, or try "
                                               "a shorter name. If it's a Windows program, download its installer "
                                               "and double-click it: many work on KantanOS.")
        self._bg(work)
        return tag

    # ----- one app -----

    @Slot(str)
    def open_detail(self, key):
        def work():
            c = _safe_card(key, full=True)
            if c:
                c["screenshots"] = [S.image(u) for u in c["screenshots"]]
                c["screenshots"] = [p for p in c["screenshots"] if p]
                self.detail.emit(json.dumps(c))
        self._bg(work)

    def _after(self, key, cmd):
        """Run an install/remove window, then tell the window what changed: as soon as the app
        is in (or out), even while its window still shows "done"."""
        self.working.emit(key, True)
        before = S.card(key).get("installed")
        try:
            proc = subprocess.Popen(cmd)
        except OSError:
            self.working.emit(key, False)
            return
        reported = False
        while proc.poll() is None:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
            S.refresh_installed(force=True)
            c = _safe_card(key)
            if c and c["installed"] != before and not reported:
                reported = True
                self.working.emit(key, False)
                self.changed.emit(json.dumps(c))
        if not reported:
            S.refresh_installed(force=True)
            c = _safe_card(key)
            self.working.emit(key, False)
            if c:
                self.changed.emit(json.dumps(c))

    @Slot(str)
    def install(self, key):
        c = S.card(key)
        cmd = S.install_command(c)
        if c["kind"] == "web":
            # Through Qt, not a bare xdg-open: Qt hands the browser this click's permission to
            # come to the front. Without it the page opens in a browser window that stays
            # behind the store, and the button looks broken.
            if not QDesktopServices.openUrl(QUrl(c["url"])):
                subprocess.Popen(cmd)
        elif cmd:
            self._bg(self._after, key, cmd)

    @Slot(str)
    def remove(self, key):
        cmd = S.remove_command(S.card(key))
        if cmd:
            self._bg(self._after, key, cmd)

    @Slot(str)
    def open(self, key):
        cmd = S.open_command(S.card(key))
        if cmd:
            subprocess.Popen(cmd, start_new_session=True)

    # ----- other buttons -----

    @Slot(str)
    def run(self, cmd_json):
        """Start a program (a JSON list) on its own, e.g. the Helper."""
        try:
            subprocess.Popen(json.loads(cmd_json), start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, ValueError):
            pass


def _safe_card(key, full=False):
    try:
        return S.card(key, full=full)
    except Exception:
        return None


def crop_top(src, frac, out):
    """Kan-chan from head to knees: the top part of a full-length picture (cached)."""
    if os.path.isfile(out) and os.path.getmtime(out) >= os.path.getmtime(src):
        return out
    img = QImage(src)
    if img.isNull():
        return src
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.copy(0, 0, img.width(), int(img.height() * frac)).save(out)
    return out


def theme_icons():
    """'image://theme/<name>' in QML: an icon from the PC's icon theme."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QIcon
    from PySide6.QtQuick import QQuickImageProvider

    class ThemeIcons(QQuickImageProvider):
        def __init__(self):
            super().__init__(QQuickImageProvider.ImageType.Pixmap)

        def requestPixmap(self, name, size, requested):
            side = max(requested.width(), requested.height(), 64)
            pm = QIcon.fromTheme(name, QIcon.fromTheme("application-x-executable")).pixmap(QSize(side, side))
            if size is not None:
                size.setWidth(pm.width())
                size.setHeight(pm.height())
            return pm
    return ThemeIcons()


def setup_engine(engine):
    """What both windows need: the theme icons and the qml folder on the import path."""
    engine.addImageProvider("theme", theme_icons())
    engine.addImportPath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml"))
