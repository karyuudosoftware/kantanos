"""Online On-Demand Recommendations (TVMaze zero-key + optional TMDB) for KantanIPTV."""
import json
import os
import re
import time
import urllib.parse
import urllib.request

import lineup
import vod

DISCOVER_CACHE = os.path.join(lineup.CACHE, "discover_cache.json")
TAG_RE = re.compile(r"<[^>]+>")

# Map network/streamer names -> KantanIPTV Streaming App id & brand color
SERVICE_MAP = [
    ("netflix", "netflix", "Netflix", "#E50914"),
    ("amazon", "prime", "Prime Video", "#00A8E1"),
    ("prime video", "prime", "Prime Video", "#00A8E1"),
    ("disney", "disney", "Disney+", "#113CCF"),
    ("apple tv", "appletv", "Apple TV+", "#27272A"),
    ("paramount", "paramount", "Paramount+", "#0064FF"),
    ("youtube", "youtube", "YouTube", "#FF0000"),
    ("discovery", "discovery", "discovery+", "#1045A1"),
    ("pluto", "pluto", "Pluto TV", "#262626"),
    ("tubi", "tubi", "Tubi", "#FA382F"),
    ("plex", "plex", "Plex", "#E5A00D"),
]


def _clean_html(text):
    if not text:
        return ""
    return " ".join(TAG_RE.sub("", text).split())


def _match_service(name):
    low = (name or "").lower()
    for needle, app_id, label, color in SERVICE_MAP:
        if needle in low:
            return app_id, label, color
    return None, (name or "On Demand"), "#1D4ED8"


def _search_url_for(app_id, title):
    q = urllib.parse.quote_plus(title)
    urls = {
        "netflix": f"https://www.netflix.com/search?q={q}",
        "prime": f"https://www.primevideo.com/search/ref=atv_nb_sr?phrase={q}",
        "disney": f"https://www.disneyplus.com/search?q={q}",
        "appletv": f"https://tv.apple.com/search?term={q}",
        "paramount": f"https://www.paramountplus.com/search/",
        "youtube": f"https://www.youtube.com/results?search_query={q}",
        "tubi": f"https://tubitv.com/search/{q}",
        "pluto": "https://pluto.tv",
        "plex": f"https://app.plex.tv/desktop/#!/search?query={q}",
    }
    return urls.get(app_id, f"https://www.youtube.com/results?search_query={q}+trailer")


def _fetch_json(url, headers=None, timeout=12):
    hdrs = {"User-Agent": lineup.UA, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _fetch_tvmaze():
    """Zero-key public TVMaze popular & streaming shows (English flagship titles + streaming hits)."""
    items = []
    seen = set()

    # 1) High-weight popular English shows from TVMaze index (prestige TV + major streaming hits)
    try:
        shows = _fetch_json("https://api.tvmaze.com/shows?page=0")
        shows.sort(
            key=lambda s: (
                1 if s.get("language") == "English" else 0,
                (s.get("weight") or 0),
                (s.get("rating") or {}).get("average") or 0,
            ),
            reverse=True,
        )
        for show in shows:
            sid = show.get("id")
            if not sid or sid in seen:
                continue
            if show.get("language") != "English":
                continue
            img = (show.get("image") or {}).get("original") or ""
            if not img:
                continue
            wc = (show.get("webChannel") or {}).get("name") or (show.get("network") or {}).get("name") or ""
            app_id, svc_label, color = _match_service(wc)
            if not app_id:
                if not wc:
                    continue
                app_id = "prime"
            seen.add(sid)
            rating = (show.get("rating") or {}).get("average")
            genres = ", ".join((show.get("genres") or [])[:2])
            items.append({
                "title": show.get("name", "Untitled"),
                "kind": "series",
                "service": svc_label,
                "app_id": app_id,
                "accent": color,
                "rating": f"★ {rating:.1f}" if rating else "",
                "genres": genres or "TV Series",
                "desc": _clean_html(show.get("summary")),
                "poster": img,
                "backdrop": img,
                "url": _search_url_for(app_id, show.get("name", "")),
            })
            if len(items) >= 20:
                break
    except Exception:
        pass

    # 2) Mix in recent English Netflix/Prime/Disney+/Apple TV+ premieres from web schedule
    try:
        sched = _fetch_json("https://api.tvmaze.com/schedule/web")
        for ep in sched:
            show = (ep.get("_embedded") or {}).get("show") or {}
            sid = show.get("id")
            if not sid or sid in seen or show.get("language") != "English":
                continue
            img = (show.get("image") or {}).get("original") or ""
            if not img:
                continue
            wc = (show.get("webChannel") or {}).get("name") or ""
            app_id, svc_label, color = _match_service(wc)
            if app_id not in ("netflix", "prime", "disney", "appletv", "paramount"):
                continue
            seen.add(sid)
            rating = (show.get("rating") or {}).get("average")
            genres = ", ".join((show.get("genres") or [])[:2])
            items.insert(0, {
                "title": show.get("name", "Untitled"),
                "kind": "series",
                "service": svc_label,
                "app_id": app_id,
                "accent": color,
                "rating": f"★ {rating:.1f}" if rating else "",
                "genres": genres or "New Premiere",
                "desc": _clean_html(show.get("summary")),
                "poster": img,
                "backdrop": img,
                "url": _search_url_for(app_id, show.get("name", "")),
            })
            if len(items) >= 28:
                break
    except Exception:
        pass

    return items[:28]


def _fetch_tmdb(api_key):
    """Optional TMDB trending movies & TV shows with true 1080p backdrops + 2:3 posters."""
    api_key = (api_key or "").strip()
    if not api_key:
        return []
    headers = {}
    if len(api_key) > 50 and "." in api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        url = "https://api.themoviedb.org/3/trending/all/week?language=en-US"
    else:
        url = f"https://api.themoviedb.org/3/trending/all/week?language=en-US&api_key={urllib.parse.quote(api_key)}"
    data = _fetch_json(url, headers=headers)
    items = []
    for r in data.get("results", [])[:24]:
        title = r.get("title") or r.get("name") or ""
        if not title:
            continue
        bd = r.get("backdrop_path")
        ps = r.get("poster_path")
        backdrop = f"https://image.tmdb.org/t/p/w1280{bd}" if bd else (f"https://image.tmdb.org/t/p/w780{ps}" if ps else "")
        poster = f"https://image.tmdb.org/t/p/w500{ps}" if ps else backdrop
        if not backdrop:
            continue
        media_type = r.get("media_type", "movie")
        rating = r.get("vote_average")
        items.append({
            "title": title,
            "kind": "movie" if media_type == "movie" else "series",
            "service": "Trending Movie" if media_type == "movie" else "Trending Series",
            "app_id": "netflix",
            "accent": "#22D3EE" if media_type == "movie" else "#A855F7",
            "rating": f"★ {rating:.1f}" if rating else "",
            "genres": (r.get("release_date") or r.get("first_air_date") or "")[:4] or "On Demand",
            "desc": r.get("overview", ""),
            "poster": poster,
            "backdrop": backdrop,
            "url": _search_url_for("netflix", title),
        })
    return items


def load_cached():
    try:
        with open(DISCOVER_CACHE, encoding="utf-8") as f:
            d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("items"), list):
                return d
    except (OSError, ValueError):
        pass
    return {"ts": 0, "items": []}


def fetch_trending(tmdb_key="", force=False):
    cached = load_cached()
    age = time.time() - cached.get("ts", 0)
    if not force and cached.get("items") and age < 12 * 3600 and cached.get("has_tmdb") == bool(tmdb_key.strip()):
        return cached["items"]

    items = []
    if tmdb_key.strip():
        try:
            items = _fetch_tmdb(tmdb_key)
        except Exception:
            items = []
    if not items:
        items = _fetch_tvmaze()

    if items:
        os.makedirs(os.path.dirname(DISCOVER_CACHE), exist_ok=True)
        tmp = DISCOVER_CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"ts": time.time(), "has_tmdb": bool(tmdb_key.strip()), "items": items}, f)
        os.replace(tmp, DISCOVER_CACHE)
    return items or cached.get("items", [])


def match_local_vod(title, vod_catalog):
    """If a recommended title exists in the user's M3U VOD library, return ('movie'|'series', obj)."""
    t = re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()
    if not t:
        return None
    for m in vod_catalog.get("movies", []):
        mt = re.sub(r"[^a-z0-9]+", " ", m.get("title", "").lower()).strip()
        if mt == t or mt.startswith(t + " "):
            return ("movie", m)
    for s in vod_catalog.get("series", []):
        st = re.sub(r"[^a-z0-9]+", " ", s.get("title", "").lower()).strip()
        if st == t or st.startswith(t + " "):
            return ("series", s)
    return None
