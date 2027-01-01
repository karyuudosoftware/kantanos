"""M3U VOD (Movies & Series) parser, poster cache, and Streaming Apps catalog for KantanIPTV."""
import collections
import hashlib
import json
import os
import re
import subprocess
import threading
import urllib.request

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage, QPixmap

import lineup

VOD_CACHE = os.path.join(lineup.DATA, "vod_catalog.json")
POSTER_DIR = os.path.join(lineup.CACHE, "vod_posters_hd")

ATTR_RE = re.compile(r'([a-zA-Z0-9_-]+)="([^"]*)"')
SERIES_RE = re.compile(r"^(.*?)\s+[Ss](\d{1,2})\s*[Ee](\d{1,3})\b(.*)$")
YEAR_RE = re.compile(r"\((19\d\d|20\d\d)\)")
VOD_EXT_RE = re.compile(r"\.(mp4|mkv|avi|mov|m4v|webm)(\?|$)", re.I)
SERIES_GROUP_RE = re.compile(r"\b(series|box ?set|tv ?show|episodes?|season)\b", re.I)
MOVIE_GROUP_RE = re.compile(r"\b(vod|movie|film|cinema|4k|uhd|netflix|prime|disney|hbo|apple)\b", re.I)

STREAMING_APPS = [
    {
        "id": "netflix",
        "name": "Netflix",
        "section": "Featured",
        "url": "https://www.netflix.com",
        "bg": "#141414",
        "bg2": "#2a0709",
        "accent": "#E50914",
        "mark": "NETFLIX",
        "desc": "Watch award-winning Netflix Originals, films, documentaries and series on demand.",
    },
    {
        "id": "prime",
        "name": "Prime Video",
        "section": "Featured",
        "url": "https://www.primevideo.com",
        "bg": "#001A2C",
        "bg2": "#003C66",
        "accent": "#00A8E1",
        "mark": "prime video",
        "desc": "Stream Amazon Originals, blockbuster movies, live sport and add-on channels.",
    },
    {
        "id": "disney",
        "name": "Disney+",
        "section": "Featured",
        "url": "https://www.disneyplus.com",
        "bg": "#061030",
        "bg2": "#113CCF",
        "accent": "#3B82F6",
        "mark": "Disney+",
        "desc": "The streaming home of Disney, Pixar, Marvel, Star Wars, National Geographic and Star.",
    },
    {
        "id": "youtube",
        "name": "YouTube",
        "section": "Featured",
        "url": "https://www.youtube.com",
        "bg": "#181818",
        "bg2": "#3D0A0A",
        "accent": "#FF0000",
        "mark": "▶ YouTube",
        "desc": "Watch the latest videos, music, gaming, live streams and your subscriptions in HD/4K.",
    },
    {
        "id": "appletv",
        "name": "Apple TV+",
        "section": "Featured",
        "url": "https://tv.apple.com",
        "bg": "#0E0E10",
        "bg2": "#27272A",
        "accent": "#E4E4E7",
        "mark": "tv+",
        "desc": "Critically acclaimed Apple Original series, feature films and live Friday Night Baseball.",
    },
    {
        "id": "paramount",
        "name": "Paramount+",
        "section": "Featured",
        "url": "https://www.paramountplus.com",
        "bg": "#002366",
        "bg2": "#0064FF",
        "accent": "#60A5FA",
        "mark": "Paramount+",
        "desc": "A mountain of entertainment: blockbuster movies, original dramas and live channels.",
    },
    {
        "id": "plex",
        "name": "Plex",
        "section": "Featured",
        "url": "https://app.plex.tv",
        "bg": "#1B160B",
        "bg2": "#3B2D0B",
        "accent": "#E5A00D",
        "mark": "plex",
        "desc": "Stream your personal media library alongside thousands of free movies and live TV.",
    },
    {
        "id": "spotify",
        "name": "Spotify",
        "section": "New in",
        "url": "https://open.spotify.com",
        "bg": "#0B2415",
        "bg2": "#14532D",
        "accent": "#1DB954",
        "mark": "Spotify",
        "desc": "Play millions of tracks, curated playlists, albums and podcasts straight from your TV.",
    },
    {
        "id": "discovery",
        "name": "discovery+",
        "section": "New in",
        "url": "https://www.discoveryplus.com",
        "bg": "#071E4A",
        "bg2": "#1045A1",
        "accent": "#38BDF8",
        "mark": "discovery+",
        "desc": "Real-life entertainment, true crime, documentaries, motorsport and live TNT Sports.",
    },
    {
        "id": "dazn",
        "name": "DAZN",
        "section": "New in",
        "url": "https://www.dazn.com",
        "bg": "#0C0D0E",
        "bg2": "#222629",
        "accent": "#F8FAFC",
        "mark": "DAZN",
        "desc": "Live and on-demand boxing, MMA, football, motorsport and global sports coverage.",
    },
    {
        "id": "twitch",
        "name": "Twitch",
        "section": "New in",
        "url": "https://www.twitch.tv",
        "bg": "#1B0F33",
        "bg2": "#4C1D95",
        "accent": "#9146FF",
        "mark": "twitch",
        "desc": "Watch live gaming, esports tournaments, music and creators streaming right now.",
    },
    {
        "id": "pluto",
        "name": "Pluto TV",
        "section": "New in",
        "url": "https://pluto.tv",
        "bg": "#111111",
        "bg2": "#262626",
        "accent": "#FFF200",
        "mark": "pluto tv",
        "desc": "Drop in for free movies, curated live channels and binge-worthy box sets.",
    },
    {
        "id": "tubi",
        "name": "Tubi",
        "section": "New in",
        "url": "https://tubitv.com",
        "bg": "#2B081B",
        "bg2": "#7C1532",
        "accent": "#FA382F",
        "mark": "tubi",
        "desc": "Thousands of free movies and TV series on demand with no subscription required.",
    },
]


def launch_app(app_info):
    import sys
    url = app_info.get("url")
    if not url:
        return
    try:
        if os.name == "nt":
            os.startfile(url)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def _read_m3u_text(source, max_age=3600):
    if lineup.is_link(source):
        data = lineup.fetch(source, max_age=max_age, timeout=45)
        return data.decode("utf-8", "replace")
    if os.path.isfile(source):
        with open(source, "rb") as f:
            return f.read().decode("utf-8", "replace")
    return ""


def parse_m3u_vod(cfg, log=lambda _m: None, max_age=0):
    """Parse VOD movies & series from all configured custom M3U providers."""
    movies = []
    series_map = collections.defaultdict(lambda: {"title": "", "group": "", "poster": "", "provider": "", "episodes": []})
    seen_urls = set()

    for prov in lineup.providers(cfg):
        src = prov.get("m3u", "").strip()
        if not src:
            continue
        pname = prov.get("name", "My provider")
        log(f"Scanning VOD in {pname}...")
        try:
            text = _read_m3u_text(src, max_age=max_age)
        except Exception as exc:
            log(f"VOD scan skipped for {pname}: {exc}")
            continue

        cur = None
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("#EXTINF"):
                attrs = dict(ATTR_RE.findall(line))
                title = line.rsplit(",", 1)[-1].strip() if "," in line else ""
                cur = {
                    "title": title or attrs.get("tvg-name", "Untitled"),
                    "group": attrs.get("group-title", "").strip(),
                    "poster": attrs.get("tvg-logo", "").strip(),
                    "provider": pname,
                }
            elif not line.startswith("#") and cur:
                url = line
                if url in seen_urls:
                    cur = None
                    continue
                is_vod_url = bool(VOD_EXT_RE.search(url) or "/movie/" in url.lower() or "/series/" in url.lower())
                grp = cur["group"]
                m_ser = SERIES_RE.match(cur["title"])
                is_series = bool("/series/" in url.lower() or m_ser or SERIES_GROUP_RE.search(grp))
                is_movie = bool("/movie/" in url.lower() or (is_vod_url and not is_series) or MOVIE_GROUP_RE.search(grp))

                # Skip live-only streams unless explicitly VOD or series
                if not (is_vod_url or is_series or (MOVIE_GROUP_RE.search(grp) and not "/live/" in url.lower())):
                    cur = None
                    continue

                seen_urls.add(url)
                if is_series:
                    if m_ser:
                        show_name = m_ser.group(1).strip(" -|:")
                        season = int(m_ser.group(2))
                        ep_num = int(m_ser.group(3))
                        ep_tail = m_ser.group(4).strip(" -|:")
                    else:
                        show_name = cur["title"]
                        season, ep_num, ep_tail = 1, 1, ""
                    skey = show_name.lower()
                    entry = series_map[skey]
                    if not entry["title"]:
                        entry["title"] = show_name
                        entry["group"] = grp or "Box Sets"
                        entry["poster"] = cur["poster"]
                        entry["provider"] = pname
                    elif not entry["poster"] and cur["poster"]:
                        entry["poster"] = cur["poster"]
                    entry["episodes"].append({
                        "season": season,
                        "episode": ep_num,
                        "title": ep_tail or f"S{season:02d}E{ep_num:02d}",
                        "url": url,
                        "poster": cur["poster"],
                    })
                elif is_movie:
                    ym = YEAR_RE.search(cur["title"])
                    movies.append({
                        "title": cur["title"],
                        "group": grp or "Movies",
                        "poster": cur["poster"],
                        "provider": pname,
                        "year": ym.group(1) if ym else "",
                        "url": url,
                    })
                cur = None

    series_list = []
    for entry in series_map.values():
        entry["episodes"].sort(key=lambda e: (e["season"], e["episode"]))
        series_list.append(entry)
    series_list.sort(key=lambda s: s["title"].lower())
    movies.sort(key=lambda m: m["title"].lower())

    catalog = {"movies": movies, "series": series_list}
    save_catalog(catalog)
    return catalog


def save_catalog(catalog):
    os.makedirs(os.path.dirname(VOD_CACHE), exist_ok=True)
    tmp = VOD_CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(catalog, f)
    os.replace(tmp, VOD_CACHE)


def load_catalog():
    try:
        with open(VOD_CACHE, encoding="utf-8") as f:
            d = json.load(f)
            if isinstance(d, dict) and "movies" in d and "series" in d:
                return d
    except (OSError, ValueError):
        pass
    return {"movies": [], "series": []}


class PosterStore(QObject):
    """Async poster/thumbnail loader with disk cache for VOD Movies & Box Sets."""

    ready = Signal(str)

    def __init__(self, parent=None, workers=4):
        super().__init__(parent)
        self.mem = {}
        self.asked = set()
        self.queue = collections.deque()
        self.wake = threading.Condition()
        self.threads = []
        self.workers = workers

    def _path(self, url):
        h = hashlib.sha1(url.encode("utf-8")).hexdigest()
        return os.path.join(POSTER_DIR, h + ".jpg")

    def _upgrade_hd_url(self, url):
        """Request 1920x1080 (1080p) artwork from image CDNs that use width/height query params."""
        if "?" not in url:
            return url
        base, qs = url.split("?", 1)
        changed = False
        out = []
        for part in qs.split("&"):
            if "=" in part:
                k, v = part.split("=", 1)
                kl = k.lower()
                if kl in ("w", "width") and v.isdigit() and int(v) < 1920:
                    out.append(f"{k}=1920")
                    changed = True
                    continue
                if kl in ("h", "height") and v.isdigit() and int(v) < 1080:
                    out.append(f"{k}=1080")
                    changed = True
                    continue
                if kl in ("q", "quality") and v.isdigit() and int(v) < 92:
                    out.append(f"{k}=92")
                    changed = True
                    continue
            out.append(part)
        return f"{base}?{'&'.join(out)}" if changed else url

    def get(self, url):
        if not url or not lineup.is_link(url):
            return None
        if url in self.mem:
            return self.mem[url]
        path = self._path(url)
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            img = QImage(path)
            if not img.isNull():
                pix = QPixmap.fromImage(img)
                self.mem[url] = pix
                return pix
        elif os.path.isfile(path):
            self.mem[url] = None
            return None
        self._ask(url)
        return None

    def _ask(self, url):
        if url in self.asked:
            return
        self.asked.add(url)
        with self.wake:
            self.queue.append(url)
            while len(self.queue) > 100:
                self.asked.discard(self.queue.popleft())
            self.wake.notify()
        while len(self.threads) < self.workers:
            t = threading.Thread(target=self._work, daemon=True)
            self.threads.append(t)
            t.start()

    @staticmethod
    def _sniff_format(data):
        head = bytes(data[:64])
        if head.startswith(b"\xff\xd8\xff"):
            return b"jpeg"
        if head.startswith(b"\x89PNG\r\n\x1a\n"):
            return b"png"
        if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
            return b"webp"
        if head.startswith((b"GIF87a", b"GIF89a")):
            return b"gif"
        if head.startswith(b"BM"):
            return b"bmp"
        if len(head) >= 12 and head[4:8] == b"ftyp" and head[8:12] in (b"avif", b"avis", b"mif1"):
            return b"avif"
        return b""

    def _fetch_image(self, url):
        import tempfile
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImageReader

        req = urllib.request.Request(url, headers={"User-Agent": lineup.UA, "Accept": "image/*"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = r.read(12 * 1024 * 1024)
        if not data:
            return None
        fmt = self._sniff_format(data)
        if not fmt:
            return None
        # Decode via a temp file path with explicit format (QImageReader(path, fmt)) instead of
        # QImage.fromData(data): in PySide6 6.12+, QImage.fromData() holds the Python GIL while
        # locking Qt's global image-handler mutex, which can AB-BA deadlock concurrent decoders.
        os.makedirs(POSTER_DIR, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix="poster_", dir=POSTER_DIR)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            reader = QImageReader(tmp_path, fmt)
            size = reader.size()
            if size.isValid() and size.width() > 1920:
                reader.setScaledSize(size.scaled(1920, 1080, Qt.AspectRatioMode.KeepAspectRatio))
            img = reader.read()
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        return None if img.isNull() else img

    def _work(self):
        from PySide6.QtCore import Qt

        while True:
            with self.wake:
                while not self.queue:
                    self.wake.wait()
                url = self.queue.pop()
            try:
                os.makedirs(POSTER_DIR, exist_ok=True)
                path = self._path(url)
                hd_url = self._upgrade_hd_url(url)
                img = None
                if hd_url != url:
                    try:
                        img = self._fetch_image(hd_url)
                    except Exception:
                        img = None
                if img is None:
                    img = self._fetch_image(url)
                if img is not None:
                    # Keep full 1080p resolution (only cap extreme >1920px images smoothly)
                    if img.width() > 1920:
                        img = img.scaledToWidth(1920, Qt.TransformationMode.SmoothTransformation)
                    img.save(path + ".tmp", "JPEG", 92)
                    os.replace(path + ".tmp", path)
                else:
                    open(path, "wb").close()
            except Exception:
                try:
                    open(self._path(url), "wb").close()
                except OSError:
                    pass
            try:
                self.ready.emit(url)
            except RuntimeError:
                return
