"""KantanOS App Store and Welcome: what is known about an app, in plain words.

Where it comes from:
  catalog.json (next to this file)   hand-picked apps, our own descriptions, shelves
  Flathub's public API               search, sizes, installs, icons, screenshots
  GNOME's review service (ODRS)      star ratings
  GitHub's public API                the latest AppImage of the few GitHub apps in the catalog
  app-install (KantanOS)             apps from their makers' libraries and Fedora's library

Everything fetched is kept in ~/.cache/kantanos/store for a day, so the store opens fast and
works for a while without the internet. Nothing personal is sent anywhere.
"""
import hashlib
import html
import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import importlib.machinery
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG_FILE = os.environ.get("KANTAN_STORE_CATALOG", os.path.join(HERE, "catalog.json"))
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "kantanos", "store")
FLATHUB = "https://flathub.org/api/v2"
ODRS = "https://odrs.gnome.org/1.0/reviews/api/ratings/"
AGENT = "KantanOS-AppStore/1"
APP_INSTALL = "/usr/libexec/kantanos/app-install"
INSTALL_WINDOW = "/usr/libexec/kantanos/install-window"
UBUNTU_APPS = "/usr/libexec/kantanos/ubuntu-apps"     # apps made only for Ubuntu (Claude)
DAY = 24 * 3600

with open(CATALOG_FILE, encoding="utf-8") as _f:
    CATALOG = json.load(_f)

_lock = threading.Lock()
_installed = {"at": 0.0, "apps": set(), "runtimes": set()}


# ---------- plain words ----------

def mb(n):
    """1_234_000 -> '1 MB'; 1_500_000_000 -> '1.5 GB'."""
    if not n:
        return ""
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{max(1, round(n / 1e6))} MB"


def count(n):
    """6343407 -> '6.3 million'; 370123 -> '370,000'; 1234 -> '1,234'."""
    if not n:
        return ""
    if n >= 1e6:
        return f"{n / 1e6:.1f} million".replace(".0 million", " million")
    if n >= 1e5:
        return f"{round(n, -4):,.0f}"
    return f"{n:,}"


def plain_text(markup):
    """Flathub's description markup as short plain paragraphs."""
    t = re.sub(r"\s+", " ", markup or "")
    t = re.sub(r"<li>\s*", "• ", t)
    t = re.sub(r"</(p|li|ul|ol)>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    return "\n".join(ln.strip() for ln in t.splitlines() if ln.strip())


def stars(r):
    """ODRS counts -> (average, how many reviews); (0, 0) when there are too few to mean much."""
    if not isinstance(r, dict):
        return 0.0, 0
    total = sum(r.get(f"star{i}", 0) for i in range(1, 6))
    if total < 10:
        return 0.0, total
    return round(sum(i * r.get(f"star{i}", 0) for i in range(1, 6)) / total, 1), total


# ---------- fetching, with a day's cache ----------

def _cache_path(key):
    return os.path.join(CACHE, hashlib.sha1(key.encode()).hexdigest()[:20])


NET = {"offline": False}     # True after a request got no answer (the window says so)


def offline():
    """Did the last internet request get no answer at all?"""
    return NET["offline"]


def fetch(url, data=None, max_age=DAY, raw=False, timeout=20):
    """GET (or POST JSON) with a cache. Returns parsed JSON (or bytes with raw=True), or None."""
    key = url + (json.dumps(data, sort_keys=True) if data is not None else "")
    path = _cache_path(key)
    try:
        if time.time() - os.path.getmtime(path) < max_age:
            with open(path, "rb") as f:
                body = f.read()
            return body if raw else json.loads(body)
    except (OSError, ValueError):
        pass
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Content-Type": "application/json"},
                                     data=json.dumps(data).encode() if data is not None else None)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
        NET["offline"] = False
        try:                                   # a full disk only loses the cache copy, not the answer
            os.makedirs(CACHE, exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(body)
            os.replace(tmp, path)
        except OSError:
            pass
        return body if raw else json.loads(body)
    except Exception as e:
        # no answer at all (not an error page from the site): the internet is probably off
        if isinstance(e, (urllib.error.URLError, OSError)) and not isinstance(e, urllib.error.HTTPError):
            NET["offline"] = True
        try:                                   # offline: an old copy is better than nothing
            with open(path, "rb") as f:
                body = f.read()
            return body if raw else json.loads(body)
        except (OSError, ValueError):
            return None


def image(url):
    """A picture from the internet as a local file (for the window). '' if it can't be had."""
    if not url:
        return ""
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1][:5] or ".png"
    path = _cache_path(url) + ext
    if os.path.isfile(path) and os.path.getsize(path) > 0:
        return path
    body = fetch(url, raw=True, max_age=30 * DAY)
    if not body:
        return ""
    with open(path, "wb") as f:
        f.write(body)
    return path


# ---------- what's on this PC ----------

def refresh_installed(force=False):
    with _lock:
        if not force and time.time() - _installed["at"] < 5:
            return
        apps, runtimes = set(), set()
        for kind, into in (("--app", apps), ("--runtime", runtimes)):
            try:
                out = subprocess.run(["flatpak", "list", kind, "--columns=ref"], capture_output=True,
                                     text=True, timeout=30).stdout
            except (OSError, subprocess.TimeoutExpired):
                out = ""
            for ref in out.split():
                parts = ref.split("/")
                into.add(parts[0] if kind == "--app" else "/".join(parts[i] for i in (0, 2)))
        _installed.update(at=time.time(), apps=apps, runtimes=runtimes)


def installed_flatpaks():
    refresh_installed()
    return set(_installed["apps"])


def runtime_installed(runtime):
    """'org.kde.Platform/x86_64/6.8' -> is that platform already on this PC?"""
    refresh_installed()
    name, _, rest = runtime.partition("/")
    branch = rest.rpartition("/")[2]
    return f"{name}/{branch}" in _installed["runtimes"]


def rpm_installed(name):
    try:
        return subprocess.run(["rpm", "-q", "--quiet", name], timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def appimage_installed(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return os.path.isfile(os.path.expanduser(f"~/.local/share/applications/appimage-{slug}.desktop"))


def _app_install():
    """KantanOS's app-install script, used as a library (its maker list and Fedora lookup)."""
    global _APP_INSTALL_MOD
    if _APP_INSTALL_MOD is None:
        loader = importlib.machinery.SourceFileLoader("kantan_app_install", APP_INSTALL)
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(mod)
        _APP_INSTALL_MOD = mod
    return _APP_INSTALL_MOD


_APP_INSTALL_MOD = None


# ---------- one app, as the store and Welcome show it ----------

def blank(key):
    return {"key": key, "kind": "", "id": "", "name": "", "about": "", "icon": "", "iconName": "",
            "installs": "", "rating": 0.0, "reviews": 0, "download": "", "onDrive": "", "shared": "",
            "verified": False, "developer": "", "updated": "", "description": "", "screenshots": [],
            "installed": False, "where": "", "url": "", "note": "", "openLabel": ""}


def card(key, full=False):
    """An app by catalog key: a Flathub id, 'maker:nordvpn', 'github:owner/repo', 'web:artcraft',
    'builtin:tv' or 'fedora:package'. full=True adds the description, screenshots and sizes."""
    c = blank(key)
    kind, _, ident = key.partition(":") if ":" in key else ("flathub", "", key)
    c["kind"], c["id"] = kind, ident
    if kind == "builtin":
        b = CATALOG["builtin"][ident]
        c.update(name=b["name"], about=b["about"], iconName=b["icon"], installed=True, where="Comes with KantanOS",
                 openLabel=b.get("openLabel", ""))
        return c
    if kind == "ubuntu":
        u = CATALOG["ubuntu"][ident]
        c.update(name=u["name"], about=u["about"], iconName=u["icon"], where=u["where"],
                 installed=subprocess.run([UBUNTU_APPS, "installed", ident]).returncode == 0,
                 note="Made only for Ubuntu: KantanOS installs it in its own hidden Ubuntu helper, "
                      "and it opens like any other app.")
        return c
    if kind == "web":
        w = CATALOG["web"][ident]
        c.update(name=w["name"], about=w["about"], iconName="internet-web-browser", url=w["url"],
                 where="From its maker's website", note="Opens the maker's website, where you can get it.")
        return c
    if kind == "maker":
        k = _app_install().KNOWN[ident]
        c.update(name=k["name"], about=k["about"], iconName="network-vpn", where="From its maker",
                 installed=all(rpm_installed(p) for p in k["packages"]),
                 note="Installs into the system, so it's ready after the PC restarts once.")
        return c
    if kind == "fedora":
        c.update(name=ident, about=_fedora_about.get(ident, ""), iconName="package-x-generic", where="From Fedora's library", installed=rpm_installed(ident),
                 note="Installs into the system, so it's ready after the PC restarts once.")
        return c
    if kind == "github":
        g = CATALOG["github"][ident]
        c.update(name=g["name"], about=g["about"], iconName="application-x-executable", where="From GitHub",
                 installed=appimage_installed(g["name"]),
                 note="Made by its own team, outside the app store. KantanOS checked it before listing it here.")
        if full:
            rel = fetch(f"https://api.github.com/repos/{ident}/releases/latest") or {}
            asset = github_asset(rel, g["asset"])
            if asset:
                c["download"] = mb(asset.get("size"))
                c["updated"] = (rel.get("published_at") or "")[:10]
            repo = fetch(f"https://api.github.com/repos/{ident}") or {}
            if repo.get("stargazers_count"):
                c["installs"] = f"{count(repo['stargazers_count'])} stars on GitHub"
        return c

    # Flathub
    pick = CATALOG["apps"].get(ident, {})
    hit = flathub_hit(ident)
    c.update(name=pick.get("name") or hit.get("name") or ident, about=pick.get("about") or hit.get("summary") or "",
             icon=image(hit.get("icon") or ""), verified=bool(hit.get("verification_verified")),
             developer=hit.get("developer_name") or "", where="From the app store (Flathub)",
             installed=ident in installed_flatpaks())
    st = fetch(f"{FLATHUB}/stats/{ident}") or {}
    if st.get("installs_total"):
        c["installs"] = f"{count(st['installs_total'])} installs"
    c["rating"], c["reviews"] = stars(fetch(ODRS + ident))
    sm = fetch(f"{FLATHUB}/summary/{ident}") or {}
    c["download"], c["onDrive"] = mb(sm.get("download_size")), mb(sm.get("installed_size"))
    if full:
        runtime = (sm.get("metadata") or {}).get("runtime") or ""
        if runtime and not runtime_installed(runtime):
            name, _, rest = runtime.partition("/")
            branch = rest.rpartition("/")[2]
            rt = (fetch(f"{FLATHUB}/summary/{name}") or {}).get("branches", {}).get(branch, {})
            if rt.get("download_size"):
                nice = {"org.kde.Platform": "KDE", "org.gnome.Platform": "GNOME",
                        "org.freedesktop.Platform": "Freedesktop"}.get(name, name.rsplit(".", 1)[-1])
                c["shared"] = (f"The first time, it also needs the {nice} parts ({mb(rt['download_size'])} download), "
                               "which other apps share.")
        a = fetch(f"{FLATHUB}/appstream/{ident}") or {}
        c["description"] = plain_text(a.get("description"))
        if a.get("icon") and not c["icon"]:
            c["icon"] = image(a["icon"])
        rel = (a.get("releases") or [{}])[0]
        if rel.get("timestamp"):
            c["updated"] = time.strftime("%Y-%m-%d", time.gmtime(int(rel["timestamp"])))
        shots = []
        for s in (a.get("screenshots") or [])[:4]:
            sizes = [z for z in s.get("sizes", []) if z.get("src")]
            best = min(sizes, key=lambda z: abs(int(z.get("width") or 0) - 752), default=None)
            if best:
                shots.append(best["src"])
        c["screenshots"] = shots
    return c


def github_asset(release, pattern):
    for a in (release or {}).get("assets", []):
        if re.search(pattern, a.get("name", "")):
            return a
    return None


_hits = {}


def flathub_hit(app_id):
    """Name/summary/icon for one app, from search results already seen or from its appstream."""
    if app_id in _hits:
        return _hits[app_id]
    a = fetch(f"{FLATHUB}/appstream/{app_id}") or {}
    meta = a.get("metadata") or {}
    hit = {"name": a.get("name"), "summary": a.get("summary"), "icon": a.get("icon"),
           "developer_name": a.get("developer_name"),
           "verification_verified": meta.get("flathub::verification::verified")}
    _hits[app_id] = hit
    return hit


def _remember(hits):
    for h in hits:
        if h.get("app_id"):
            _hits.setdefault(h["app_id"], h)


# ---------- lists ----------

SEARCH_MAX = 60


def search(query):
    """Flathub, the maker list, GitHub picks and websites. Best matches first."""
    q = query.strip().lower()
    if not q:
        return []
    found = []
    for k, u in CATALOG["ubuntu"].items():
        if any(q == x or (len(q) >= 4 and x.startswith(q)) for x in u["words"]) or q in u["name"].lower():
            found.append(f"ubuntu:{k}")
    for k, w in CATALOG["web"].items():
        if any(q == x or q in x.split() for x in w["words"]) or q in w["name"].lower():
            found.append(f"web:{k}")
    for k, g in CATALOG["github"].items():
        if any(q == x or (len(q) >= 4 and x.startswith(q)) for x in g["words"]) or q in g["name"].lower():
            found.append(f"github:{k}")
    try:
        found += [f"maker:{m['id']}" for m in _app_install().find_known(q)]
    except Exception:
        pass
    # Flathub sends 21 results unless asked for more: ask for up to 60, like Bazaar shows
    res = fetch(f"{FLATHUB}/search", data={"query": query.strip(), "hits_per_page": SEARCH_MAX, "page": 1},
                max_age=6 * 3600) or {}
    hits = [h for h in res.get("hits", []) if h.get("type", "desktop-application") in ("desktop-application", "desktop")]
    _remember(hits)

    def rank(i_h):
        # the app with that very name first, then names starting with it, then ones that
        # mention it ("WhatsApp" for the WhatsApp apps by other people), then Flathub's order
        i, h = i_h
        name = (h.get("name") or "").lower()
        about = name + " " + (h.get("summary") or "").lower() + " " + (h.get("description") or "").lower()
        exact = name == q or h["app_id"].lower().endswith("." + q.replace(" ", ""))
        return (not exact, not name.startswith(q), q not in about, i)
    found += [h["app_id"] for _i, h in sorted(enumerate(hits), key=rank) if h["app_id"] not in found]
    return found


def close_match(query, keys):
    """Is one of these results clearly the app that was typed?"""
    q = re.sub(r"[^a-z0-9]", "", query.lower())
    for k in keys:
        if k.startswith(("maker:", "github:", "web:")):
            return True
        h = _hits.get(k, {})
        name = re.sub(r"[^a-z0-9]", "", (h.get("name") or "").lower())
        if name and (name == q or name.startswith(q) or q.startswith(name)):
            return True
    return False


_fedora_about = {}


def fedora_search(query):
    """Fedora's library (slow: up to a few minutes the first time). Keys like 'fedora:htop'."""
    try:
        found = _app_install().find_fedora(query)
    except Exception:
        return []
    for r in found:
        _fedora_about[r["id"]] = r.get("about", "")
    return [f"fedora:{r['id']}" for r in found]


def windows_only(query):
    """'photoshop' -> ('Photoshop', [keys of apps to try instead]) or None."""
    q = query.strip().lower()
    for k, w in CATALOG["windows_only"].items():
        if q == k or q == w["name"].lower() or (len(q) >= 5 and k.startswith(q)):
            return w["name"], w["try"]
    return None


def category(cat_id, limit=36):
    res = fetch(f"{FLATHUB}/collection/category/{cat_id}?page=1&per_page={limit}") or {}
    hits = res.get("hits", [])
    _remember(hits)
    return [h["app_id"] for h in hits]


def popular(limit=24):
    res = fetch(f"{FLATHUB}/collection/popular?page=1&per_page={limit}") or {}
    hits = res.get("hits", [])
    _remember(hits)
    return [h["app_id"] for h in hits]


def installed_list():
    """Apps installed from the store (Flathub), with names from the PC itself."""
    try:
        out = subprocess.run(["flatpak", "list", "--app", "--columns=application,name"], capture_output=True,
                             text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        out = ""
    keys = []
    for line in out.splitlines():
        app_id, _, name = line.partition("\t")
        if app_id and app_id not in keys:
            keys.append(app_id)
            _hits.setdefault(app_id, {"name": name})
    return keys


# ---------- doing things ----------

def install_command(c):
    """The command that installs this app in its own window (with a progress bar)."""
    if c["kind"] == "flathub":
        return [INSTALL_WINDOW, "install", c["id"], "--name", c["name"]]
    if c["kind"] == "maker":
        return [APP_INSTALL, "--package", "--repo", c["id"], "--name", c["name"]]
    if c["kind"] == "fedora":
        return [APP_INSTALL, "--package", c["id"], "--name", c["name"]]
    if c["kind"] == "github":
        return [APP_INSTALL, "--github", c["id"], "--name", c["name"]]
    if c["kind"] == "ubuntu":
        return [UBUNTU_APPS, c["id"]]
    if c["kind"] == "web":
        return ["xdg-open", c["url"]]
    return []


def remove_command(c):
    if c["kind"] == "flathub":
        return [INSTALL_WINDOW, "uninstall", c["id"], "--name", c["name"]]
    return []


def open_command(c):
    if c["kind"] == "flathub":
        return ["flatpak", "run", c["id"]]
    if c["kind"] == "builtin":
        b = CATALOG["builtin"][c["id"]]
        if b.get("open"):
            return [os.path.expanduser(a) for a in b["open"]]
        return ["gtk-launch", b["desktop"]]
    if c["kind"] == "github":
        slug = re.sub(r"[^a-z0-9]+", "-", c["name"].lower()).strip("-")
        return ["gtk-launch", f"appimage-{slug}"]
    if c["kind"] == "ubuntu":
        return ["gtk-launch", CATALOG["ubuntu"][c["id"]]["desktop"]]
    return []


def self_test():
    assert mb(58_064_423) == "58 MB" and mb(1_500_000_000) == "1.5 GB" and mb(0) == ""
    assert count(6_343_407) == "6.3 million" and count(370_123) == "370,000" and count(2_000_000) == "2 million"
    assert stars({"star1": 1, "star5": 9}) == (4.6, 10) and stars({"star5": 3}) == (0.0, 3)
    assert plain_text("<p>One &amp;\n  two</p><ul><li>A</li><li>B</li></ul>") == "One & two\n• A\n• B"
    assert windows_only("Photoshop")[0] == "Photoshop" and windows_only("vlc") is None
    for shelf in CATALOG["shelves"]:
        for k in shelf["apps"]:
            kind, _, ident = k.partition(":") if ":" in k else ("flathub", "", k)
            assert kind != "flathub" or ident in CATALOG["apps"], k
            assert kind != "github" or ident in CATALOG["github"], k
            assert kind != "web" or ident in CATALOG["web"], k
    for k in CATALOG["welcome"]["media"] + CATALOG["welcome"]["work"]:
        assert k in CATALOG["apps"], k
    for w in CATALOG["windows_only"].values():
        for k in w["try"]:
            assert ":" in k or k in CATALOG["apps"], k
    return "ok"


if __name__ == "__main__":
    print(self_test())
