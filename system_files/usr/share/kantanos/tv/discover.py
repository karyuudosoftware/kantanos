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


# ---- Rich VOD Metadata Enrichment (Movies & TV Series: Cast, Runtime, Plot, Rating, Episodes) ---
import threading as _threading

VOD_META_CACHE = os.path.join(lineup.CACHE, "vod_metadata_cache.json")
_META_LOCK = _threading.Lock()
_META_MEM = None
_CLEAN_TITLE_RE = re.compile(
    r"\s*(\(\d{4}\)|\[\d{4}\]|\b(1080p|720p|4k|uhd|hdr|bluray|webrip|web-dl|h264|x264|x265|hevc|multi|en|fr|es|hd)\b.*)$",
    re.I,
)


def _clean_vod_title(title):
    t = (title or "").strip()
    # Strip common IPTV country/quality prefixes like "EN - ", "US: ", "|4K| "
    t = re.sub(r"^(\[[^\]]+\]|\|[^|]+\||[A-Z]{2,3}\s*[-:|])\s*", "", t).strip()
    t = _CLEAN_TITLE_RE.sub("", t).strip(" -:|")
    return t or (title or "").strip()


def _fmt_runtime(minutes):
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return ""
    if m <= 0:
        return ""
    if m >= 60:
        return f"{m // 60}h {m % 60:02d}m" if m % 60 else f"{m // 60}h"
    return f"{m}m"


def _load_meta_cache():
    global _META_MEM
    if _META_MEM is not None:
        return _META_MEM
    try:
        with open(VOD_META_CACHE, encoding="utf-8") as f:
            d = json.load(f)
            if isinstance(d, dict):
                _META_MEM = d
                return _META_MEM
    except (OSError, ValueError):
        pass
    _META_MEM = {}
    return _META_MEM


def _save_meta_cache(data):
    try:
        os.makedirs(os.path.dirname(VOD_META_CACHE), exist_ok=True)
        tmp = VOD_META_CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, VOD_META_CACHE)
    except OSError:
        pass


def get_cached_vod_meta(title, kind="movie", imdb_id=""):
    imdb_clean = (imdb_id or "").strip().lower()
    with _META_LOCK:
        cache = _load_meta_cache()
        if imdb_clean and re.match(r"^tt\d+$", imdb_clean):
            hit = cache.get(f"{kind}:imdb:{imdb_clean}")
            if hit:
                return hit
        key = f"{kind}:{_clean_vod_title(title).lower()}"
        return cache.get(key)


def _fetch_tmdb_vod_meta(clean_title, kind, year, api_key):
    api_key = (api_key or "").strip()
    if not api_key:
        return None
    headers = {}
    q = urllib.parse.quote_plus(clean_title)
    ep = "movie" if kind == "movie" else "tv"
    yr_param = f"&year={year}" if (year and kind == "movie") else ""
    if len(api_key) > 50 and "." in api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        s_url = f"https://api.themoviedb.org/3/search/{ep}?query={q}&language=en-US{yr_param}"
        d_tail = "?append_to_response=credits&language=en-US"
    else:
        k = urllib.parse.quote(api_key)
        s_url = f"https://api.themoviedb.org/3/search/{ep}?query={q}&language=en-US{yr_param}&api_key={k}"
        d_tail = f"?append_to_response=credits&language=en-US&api_key={k}"
    res = _fetch_json(s_url, headers=headers, timeout=10)
    hits = res.get("results") or []
    if not hits:
        return None
    mid = hits[0].get("id")
    det = _fetch_json(f"https://api.themoviedb.org/3/{ep}/{mid}{d_tail}", headers=headers, timeout=10)
    credits = det.get("credits") or {}
    cast = [c.get("name", "") for c in (credits.get("cast") or [])[:8] if c.get("name")]
    directors = [c.get("name", "") for c in (credits.get("crew") or []) if c.get("job") == "Director"][:2]
    if not directors and kind == "series":
        directors = [c.get("name", "") for c in (det.get("created_by") or [])[:2] if c.get("name")]
    rt = det.get("runtime") if kind == "movie" else ((det.get("episode_run_time") or [0])[0])
    bd = det.get("backdrop_path")
    ps = det.get("poster_path")
    vote = det.get("vote_average")
    return {
        "title": det.get("title") or det.get("name") or clean_title,
        "year": (det.get("release_date") or det.get("first_air_date") or year or "")[:4],
        "runtime": _fmt_runtime(rt) + (" / ep" if (rt and kind == "series") else ""),
        "rating": f"★ {vote:.1f}" if vote else "",
        "genres": ", ".join(g.get("name", "") for g in (det.get("genres") or [])[:3] if g.get("name")),
        "overview": det.get("overview") or "",
        "cast": ", ".join(cast),
        "director": ", ".join(directors),
        "backdrop": f"https://image.tmdb.org/t/p/w1280{bd}" if bd else "",
        "poster": f"https://image.tmdb.org/t/p/w500{ps}" if ps else "",
        "episodes": {},
    }


def _fetch_itunes_movie_meta(clean_title, year=""):
    q = urllib.parse.quote_plus(clean_title)
    data = _fetch_json(f"https://itunes.apple.com/search?term={q}&media=movie&entity=movie&limit=6", timeout=10)
    results = data.get("results") or []
    if not results:
        return None
    low = clean_title.lower()
    best = results[0]
    for r in results:
        rn = (r.get("trackName") or "").lower()
        ry = (r.get("releaseDate") or "")[:4]
        if rn == low and (not year or ry == year):
            best = r
            break
        if rn == low:
            best = r
    ms = best.get("trackTimeMillis") or 0
    art = (best.get("artworkUrl100") or "").replace("100x100bb", "1200x1200bb")
    meta = {
        "title": best.get("trackName") or clean_title,
        "year": (best.get("releaseDate") or year or "")[:4],
        "runtime": _fmt_runtime(round(ms / 60000)) if ms else "",
        "rating": best.get("contentAdvisoryRating") or "",
        "genres": best.get("primaryGenreName") or "",
        "overview": best.get("longDescription") or best.get("shortDescription") or "",
        "cast": "",
        "director": best.get("artistName") or "",
        "backdrop": art,
        "poster": art,
        "episodes": {},
    }
    # Enrich movie cast from Wikipedia lead/infobox (zero-key) when available
    try:
        wq = urllib.parse.quote_plus(f"{meta['title']} {meta['year']} film".strip())
        ws = _fetch_json(
            f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={wq}&srlimit=1&format=json",
            timeout=6,
        )
        hits = (ws.get("query") or {}).get("search") or []
        if hits:
            page_title = urllib.parse.quote(hits[0]["title"].replace(" ", "_"))
            wt = _fetch_json(
                f"https://en.wikipedia.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main&titles={page_title}&format=json",
                timeout=6,
            )
            pages = (wt.get("query") or {}).get("pages") or {}
            for pg in pages.values():
                revs = pg.get("revisions") or []
                if not revs:
                    continue
                content = (revs[0].get("slots") or {}).get("main", {}).get("*", "")[:4500]
                m_star = re.search(r"\|\s*starring\s*=\s*(.+?)(?=\n\s*\||\n\}\})", content, re.S | re.I)
                if m_star:
                    raw_cast = m_star.group(1)
                    names = re.findall(r"\[\[(?:[^|\]]+\|)?([^|\]]+)\]\]", raw_cast)
                    if not names:
                        cleaned = re.sub(r"\{\{[^}]+\}\}|<[^>]+>", "\n", raw_cast)
                        names = [x.strip(" *•,") for x in cleaned.splitlines() if 2 < len(x.strip(" *•,")) < 40]
                    names = [n for n in names if n and not n.lower().startswith(("plainlist", "ubl", "hlist"))]
                    if names:
                        meta["cast"] = ", ".join(names[:8])
                break
    except Exception:
        pass
    return meta


def _fetch_tvmaze_series_meta(clean_title):
    q = urllib.parse.quote_plus(clean_title)
    show = _fetch_json(
        f"https://api.tvmaze.com/singlesearch/shows?q={q}&embed[]=cast&embed[]=episodes",
        timeout=10,
    )
    if not isinstance(show, dict) or not show.get("name"):
        return None
    emb = show.get("_embedded") or {}
    cast = []
    for c in (emb.get("cast") or [])[:8]:
        pname = (c.get("person") or {}).get("name") or ""
        cname = (c.get("character") or {}).get("name") or ""
        if pname:
            cast.append(f"{pname} ({cname})" if cname else pname)
    ep_map = {}
    for ep in emb.get("episodes") or []:
        s_num, e_num = ep.get("season"), ep.get("number")
        if s_num is None or e_num is None:
            continue
        ep_map[f"{int(s_num)}:{int(e_num)}"] = {
            "name": ep.get("name") or "",
            "runtime": _fmt_runtime(ep.get("runtime") or show.get("averageRuntime") or 0),
            "summary": _clean_html(ep.get("summary")),
            "image": (ep.get("image") or {}).get("original") or (ep.get("image") or {}).get("medium") or "",
        }
    rt = show.get("averageRuntime") or show.get("runtime") or 0
    rating = (show.get("rating") or {}).get("average")
    img = (show.get("image") or {}).get("original") or ""
    net = (show.get("webChannel") or {}).get("name") or (show.get("network") or {}).get("name") or ""
    prem = (show.get("premiered") or "")[:4]
    ended = (show.get("ended") or "")[:4]
    yr = f"{prem}–{ended}" if (prem and ended and ended != prem) else (f"{prem}–" if (prem and show.get("status") == "Running") else prem)
    return {
        "title": show.get("name") or clean_title,
        "year": yr,
        "runtime": f"{rt}m / ep" if rt else "",
        "rating": f"★ {rating:.1f}" if rating else "",
        "genres": ", ".join((show.get("genres") or [])[:3]),
        "network": net,
        "overview": _clean_html(show.get("summary")),
        "cast": ", ".join(cast),
        "director": net,
        "backdrop": img,
        "poster": img,
        "episodes": ep_map,
    }


def _parse_wiki_infobox_value(raw):
    names = re.findall(r"\[\[(?:[^|\]]+\|)?([^|\]]+)\]\]", raw or "")
    if not names:
        cleaned = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^/>]*/>|\{\{[^}]+\}\}|<[^>]+>", "\n", raw or "", flags=re.S)
        names = [x.strip(" *•,;") for x in cleaned.splitlines() if 2 < len(x.strip(" *•,;")) < 50]
    out = []
    for n in names:
        nl = n.lower()
        if nl.startswith(("plainlist", "ubl", "hlist", "cite ", "category:")):
            continue
        if n and n not in out:
            out.append(n)
    return out


_GENRE_PATTERNS = [
    (r"\baction\b", "Action"),
    (r"\badventure\b", "Adventure"),
    (r"\banimated\b|\banimation\b", "Animation"),
    (r"\bbiograph(?:y|ical)\b|\bbiopic\b", "Biography"),
    (r"\bcomedy\b|\bcomedic\b", "Comedy"),
    (r"\bcrime\b|\bheist\b|\bdetective\b", "Crime"),
    (r"\bdocumentary\b", "Documentary"),
    (r"\bdrama\b|\bdramatic\b", "Drama"),
    (r"\bfantasy\b", "Fantasy"),
    (r"\bhorror\b|\bgothic\b|\bslasher\b", "Horror"),
    (r"\bmusical\b", "Musical"),
    (r"\bmystery\b", "Mystery"),
    (r"\bromance\b|\bromantic\b", "Romance"),
    (r"\bscience[- ]fiction\b|\bsci-fi\b", "Sci-Fi"),
    (r"\bthriller\b|\bsuspense\b", "Thriller"),
    (r"\bwar\b", "War"),
    (r"\bwestern\b", "Western"),
]


def _extract_genres_from_summary(text):
    first = (text or "").split(".", 1)[0]
    found = []
    for pat, label in _GENRE_PATTERNS:
        if re.search(pat, first, re.I) and label not in found:
            found.append(label)
        if len(found) >= 3:
            break
    return ", ".join(found)


def _resolve_wiki_title_from_imdb(imdb_id):
    imdb_clean = (imdb_id or "").strip()
    if not re.match(r"^tt\d+$", imdb_clean, re.I):
        return None
    s_url = (
        f"https://www.wikidata.org/w/api.php?action=query&list=search"
        f"&srsearch=haswbstatement:P345={urllib.parse.quote(imdb_clean)}&format=json&srlimit=1"
    )
    ws = _fetch_json(s_url, timeout=6)
    hits = (ws.get("query") or {}).get("search") or []
    if not hits:
        return None
    qid = hits[0].get("title", "")
    if not qid.startswith("Q"):
        return None
    e_url = (
        f"https://www.wikidata.org/w/api.php?action=wbgetentities"
        f"&ids={urllib.parse.quote(qid)}&props=sitelinks&sitefilter=enwiki&format=json"
    )
    ent = _fetch_json(e_url, timeout=6)
    sitelinks = ((ent.get("entities") or {}).get(qid) or {}).get("sitelinks") or {}
    return (sitelinks.get("enwiki") or {}).get("title") or None


def _fetch_wiki_page_by_title(hit_title, clean_title, year=""):
    pt = urllib.parse.quote(hit_title.replace(" ", "_"))
    overview = ""
    poster = ""
    genres = ""
    try:
        summ = _fetch_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{pt}", timeout=8)
        overview = (summ.get("extract") or "").strip()
        poster = (summ.get("thumbnail") or {}).get("source") or ""
        genres = _extract_genres_from_summary(overview)
    except Exception:
        pass
    director = ""
    cast = ""
    runtime = ""
    found_year = year or ""
    try:
        wt = _fetch_json(
            f"https://en.wikipedia.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main&titles={pt}&format=json",
            timeout=8,
        )
        pages = (wt.get("query") or {}).get("pages") or {}
        for pg in pages.values():
            revs = pg.get("revisions") or []
            if not revs:
                continue
            content = (revs[0].get("slots") or {}).get("main", {}).get("*", "")[:5500]
            m_dir = re.search(r"\|\s*director\s*=\s*(.+?)(?=\n\s*\||\n\}\})", content, re.S | re.I)
            if m_dir:
                director = ", ".join(_parse_wiki_infobox_value(m_dir.group(1))[:2])
            m_star = re.search(r"\|\s*starring\s*=\s*(.+?)(?=\n\s*\||\n\}\})", content, re.S | re.I)
            if m_star:
                cast = ", ".join(_parse_wiki_infobox_value(m_star.group(1))[:8])
            m_rt = re.search(r"\|\s*runtime\s*=\s*([^\n|]+)", content, re.I)
            if m_rt:
                m_min = re.search(r"(\d+)\s*min", m_rt.group(1), re.I)
                if m_min:
                    runtime = _fmt_runtime(int(m_min.group(1)))
            if not found_year:
                m_rel = re.search(r"\|\s*released\s*=\s*.*?\b((?:19|20)\d{2})\b", content, re.S | re.I)
                if m_rel:
                    found_year = m_rel.group(1)
            break
    except Exception:
        pass
    if not (overview or director or cast or runtime):
        return None
    return {
        "title": clean_title,
        "year": found_year,
        "runtime": runtime,
        "rating": "",
        "genres": genres,
        "overview": overview,
        "cast": cast,
        "director": director,
        "backdrop": poster,
        "poster": poster,
        "episodes": {},
    }


def _fetch_wiki_movie_meta(clean_title, year=""):
    """Zero-key Wikipedia fallback for movie synopsis, runtime, director, cast & poster."""
    queries = [f"{clean_title} {year} film".strip()] if year else [f"{clean_title} film"]
    if year:
        queries.append(f"{clean_title} film")
    hit_title = None
    for qstr in queries:
        wq = urllib.parse.quote_plus(qstr)
        ws = _fetch_json(
            f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={wq}&srlimit=5&format=json",
            timeout=8,
        )
        hits = (ws.get("query") or {}).get("search") or []
        if not hits:
            continue
        low = clean_title.lower()
        best = None
        best_score = -1
        for h in hits:
            ht = h.get("title", "")
            ht_low = ht.lower()
            if any(bad in ht_low for bad in ("(disambiguation)", "(video game)", "(soundtrack)", "(tv series)", "(tv program)", "(tv show)")) or ht_low.endswith(" in film"):
                continue
            ht_base = re.sub(r"\s*\([^)]*\)\s*$", "", ht_low).strip()
            if ht_base != low and low not in ht_low and not (len(ht_base) >= 4 and ht_base in low):
                continue
            snip = _clean_html(h.get("snippet", "")).lower()
            score = 0
            if ht_base == low:
                score += 6
            elif low in ht_low:
                score += 3
            if "film" in ht_low or "film" in snip:
                score += 2
            if year and (year in ht or year in snip):
                score += 5
            if score > best_score:
                best_score = score
                best = ht
        if best and best_score >= 6:
            hit_title = best
            break
    if not hit_title:
        return None
    return _fetch_wiki_page_by_title(hit_title, clean_title, year=year)


def fetch_vod_metadata(title, kind="movie", year="", tmdb_key="", imdb_id=""):
    """Fetch rich Netflix-style metadata (synopsis, cast, director, runtime, rating, genres, episodes) with disk cache."""
    clean = _clean_vod_title(title)
    imdb_clean = (imdb_id or "").strip().lower()
    use_imdb = bool(imdb_clean and re.match(r"^tt\d+$", imdb_clean))
    title_key = f"{kind}:{clean.lower()}"
    key = f"{kind}:imdb:{imdb_clean}" if use_imdb else title_key
    with _META_LOCK:
        cache = _load_meta_cache()
        for k in (key, title_key):
            if k in cache and (cache[k].get("overview") or cache[k].get("runtime") or cache[k].get("cast")):
                return cache[k]

    meta = None
    if tmdb_key:
        try:
            meta = _fetch_tmdb_vod_meta(clean, kind, year, tmdb_key)
        except Exception:
            meta = None
    if meta is None and kind == "movie" and use_imdb:
        try:
            wiki_title = _resolve_wiki_title_from_imdb(imdb_clean)
            if wiki_title:
                meta = _fetch_wiki_page_by_title(wiki_title, clean, year=year)
        except Exception:
            meta = None
    if meta is None:
        try:
            if kind == "series":
                meta = _fetch_tvmaze_series_meta(clean)
            else:
                meta = _fetch_itunes_movie_meta(clean, year=year)
        except Exception:
            meta = None
    if meta is None and kind == "movie":
        try:
            meta = _fetch_wiki_movie_meta(clean, year=year)
        except Exception:
            meta = None

    if meta is None:
        meta = {
            "title": clean,
            "year": year or "",
            "runtime": "",
            "rating": "",
            "genres": "",
            "overview": "",
            "cast": "",
            "director": "",
            "backdrop": "",
            "poster": "",
            "episodes": {},
        }

    with _META_LOCK:
        cache = _load_meta_cache()
        cache[key] = meta
        _save_meta_cache(cache)
    return meta
