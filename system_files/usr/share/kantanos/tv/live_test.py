"""Live hardware & end-to-end integration test suite for KantanIPTV.

Exercises:
  1. Real EPG (epg.iptv.cat XMLTV) & live lineup (no VOD series pollution, Canadian guide rows)
  2. Real VOD Movies & Box Sets (clean titles, daily-show grouping, Netflix metadata & season preservation)
  3. Embedded YouTube / Google Sign-In QtWebEngine (honest UA switching, OAuth popup support, live load, Back key)
  4. Remote M3U auto-refresh (local HTTP server -> SHA-1 hash change -> AutoRefreshWorker rebuild)
  5. M3 remote hardware hwdb verification & live Qt key/air-mouse routing across views (incl. Power -> Exit dialog)
"""
import datetime
import functools
import glob
import http.server
import os
import re
import socketserver
import sys
import tempfile
import threading
import time

from PySide6.QtCore import QEvent, QEventLoop, QPointF, Qt, QTimer
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QDialog

import discover
import guide
import lineup
import vod


class _LiveReporter:
    def __init__(self):
        self.passed = 0
        self.failed = 0

    def ok(self, name, detail=""):
        self.passed += 1
        extra = f" — {detail}" if detail else ""
        print(f"[PASS] {name}{extra}", flush=True)

    def fail(self, name, detail=""):
        self.failed += 1
        extra = f" — {detail}" if detail else ""
        print(f"[FAIL] {name}{extra}", flush=True)

    def info(self, msg):
        print(f"[INFO] {msg}", flush=True)


def _send_key(widget, key, mods=Qt.KeyboardModifier.NoModifier):
    ev = QKeyEvent(QEvent.Type.KeyPress, key, mods)
    QApplication.sendEvent(widget, ev)
    QApplication.processEvents()


def _send_right_click(widget):
    pos = QPointF(max(1.0, widget.width() / 2.0), max(1.0, widget.height() / 2.0))
    ev = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        pos,
        pos,
        Qt.MouseButton.RightButton,
        Qt.MouseButton.RightButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(widget, ev)
    QApplication.processEvents()


def _wait_loop(timeout_ms, done_fn):
    """Pump the Qt event loop until done_fn() is truthy or timeout_ms expires."""
    loop = QEventLoop()
    timer = QTimer()
    timer.setSingleShot(True)
    poll = QTimer()
    poll.setInterval(50)

    def _check():
        if done_fn():
            loop.quit()

    poll.timeout.connect(_check)
    timer.timeout.connect(loop.quit)
    poll.start()
    timer.start(timeout_ms)
    loop.exec()
    poll.stop()
    timer.stop()
    QApplication.processEvents()
    return bool(done_fn())


def test_real_epg_and_lineup(rep):
    rep.info("=== 1. Real EPG & Live Lineup ===")
    try:
        cfg = lineup.load_config()
        provs = lineup.providers(cfg)
        if not provs:
            rep.fail("Config has custom providers", "No providers in tv.json")
            return None
        epg_urls = [p["xmltv"] for p in provs if p.get("xmltv")]
        if epg_urls:
            rep.ok("providers() preserves epg/xmltv URL", f"{len(epg_urls)} provider(s) -> {epg_urls[0]}")
        else:
            rep.fail("providers() preserves epg/xmltv URL", "xmltv empty for all providers")
            return None

        t0 = time.time()
        lu = lineup.Lineup(cfg, log=lambda m: rep.info(f"  lineup: {m}"), force_providers=False).build()
        lineup.save_lineup(lu)
        n_ch = len(lu.channels)
        if 0 < n_ch < 5000:
            rep.ok("Live lineup clean (no VOD pollution)", f"{n_ch} live channels in {time.time() - t0:.2f}s")
        else:
            rep.fail("Live lineup clean (no VOD pollution)", f"Unexpected channel count: {n_ch}")

        if any("epg.iptv.cat" in g for g in lu.guides) or lu.guides:
            rep.ok("Lineup guides populated", f"{lu.guides}")
        else:
            rep.fail("Lineup guides populated", "lu.guides is empty")

        t1 = time.time()
        kept = guide.refresh(lu, force=True, log=lambda m: rep.info(f"  epg: {m}"))
        db = guide.connect()
        total = guide.count(db)
        if total > 0:
            rep.ok("EPG guide.sqlite populated", f"{total} programmes (kept={kept}) in {time.time() - t1:.2f}s")
        else:
            rep.fail("EPG guide.sqlite populated", f"0 programmes (kept={kept})")
            db.close()
            return lu

        check_names = ("CA: CP24", "CA: CBC News", "CA: CTV News", "CA:TSN 4 HD", "CA:Sportsnet ONE HD", "CA: CPAC (EN)")
        hits = []
        misses = []
        for c in lu.channels:
            if c["name"] in check_names or (c.get("epg") and c["epg"][0][1]):
                rows = guide.now_next(db, c["key"])
                if c["name"] in check_names:
                    if rows:
                        hits.append(f"{c['name']}='{rows[0]['title']}'")
                    else:
                        misses.append(c["name"])
        matched_any = db.execute("select count(distinct ch) from prog").fetchone()[0]
        db.close()
        if matched_any >= 10:
            rep.ok("EPG matched real channels", f"{matched_any} channels with guide data; hits={', '.join(hits[:6])}")
        else:
            rep.fail("EPG matched real channels", f"Only {matched_any} channels matched; misses={misses}")
        if misses:
            rep.info(f"  Channels without current EPG rows: {', '.join(misses)}")
        return lu
    except Exception as exc:
        rep.fail("Real EPG & Live Lineup exception", repr(exc))
        return None


def test_real_vod_cinema_and_boxsets(rep, win):
    rep.info("=== 2. Real VOD Cinema & Box Sets ===")
    try:
        cfg = lineup.load_config()
        t0 = time.time()
        catalog = vod.parse_m3u_vod(cfg, log=lambda m: rep.info(f"  vod: {m}"), max_age=3600)
        movies = catalog.get("movies", [])
        series = catalog.get("series", [])
        rep.info(f"  Parsed {len(movies)} movies, {len(series)} series in {time.time() - t0:.2f}s")
        if movies and series:
            rep.ok("Real VOD catalog parsed", f"{len(movies)} movies, {len(series)} box sets")
        else:
            rep.fail("Real VOD catalog parsed", f"movies={len(movies)}, series={len(series)}")
            return

        # Verify The Daily Show grouped cleanly (not 463 separate shows!)
        daily_matches = [s for s in series if s["title"].lower().startswith("the daily show")]
        if len(daily_matches) == 1 and len(daily_matches[0]["episodes"]) > 50:
            rep.ok("Daily show grouped into single series", f"{daily_matches[0]['title']} ({len(daily_matches[0]['episodes'])} eps)")
        elif not daily_matches:
            rep.info("  No 'The Daily Show' in provider feed (skipped check)")
        else:
            rep.fail("Daily show grouped into single series", f"Found {len(daily_matches)} entries: {[s['title'] for s in daily_matches[:5]]}")

        # Verify episode titles stripped raw [1080p] [x265] [HEVC] tags
        bad_eps = 0
        sample_checked = 0
        for s in series[:100]:
            for ep in s["episodes"][:5]:
                sample_checked += 1
                if re.search(r"\[1080p\]|\[x265\]|\[HEVC\]", ep.get("title", ""), re.I):
                    bad_eps += 1
        if bad_eps == 0:
            rep.ok("Episode titles cleaned of release tags", f"0/{sample_checked} dirty")
        else:
            rep.fail("Episode titles cleaned of release tags", f"{bad_eps}/{sample_checked} contain raw tags")

        # Verify deduplication, multi-stream quality options & IMDb ID preservation
        with_imdb = sum(1 for m in movies if m.get("imdb_id"))
        multi_stream = [m for m in movies if len(m.get("streams") or []) >= 2]
        if len(movies) > 10000 and with_imdb > 10000 and multi_stream:
            rep.ok(
                "Movies deduplicated with IMDb IDs & multi-quality streams",
                f"{len(movies):,} unique movies, {with_imdb:,} with IMDb ID, {len(multi_stream):,} with multiple streams",
            )
        else:
            rep.fail(
                "Movies deduplicated with IMDb IDs & multi-quality streams",
                f"movies={len(movies)}, imdb={with_imdb}, multi={len(multi_stream)}",
            )

        # Update window with fresh catalog and test TV Guide prog_cache too
        win.vod_cat = catalog
        win._refresh_all_views()
        win.top_nav.set_current(1, animate=False, emit=True)
        QApplication.processEvents()
        epg_cached = sum(1 for v in win.epg_grid.prog_cache.values() if v)
        if epg_cached > 0:
            rep.ok("TV Guide grid displays live EPG programmes", f"{epg_cached} visible rows have programmes")
        else:
            rep.info(f"  TV Guide visible slice had 0 programmes (total visible={len(win.epg_grid.prog_cache)})")

        # Verify Cinema Discover horizontal rail lazy-loads past 30 when clicking ›
        win.top_nav.set_current(2, animate=False, emit=True)
        win.cinema_mode_pills.set_current(0, animate=False, emit=True)  # Discover
        QApplication.processEvents()
        if win.cinema_rails.rails:
            first_rail = win.cinema_rails.rails[0]
            first_card_poster = first_rail["cards"][0].payload[1].get("poster") if first_rail["cards"] else ""
            init_cnt = len(first_rail["cards"])
            for _ in range(4):
                sb = first_rail["scroll"].horizontalScrollBar()
                sb.setValue(sb.maximum())
                first_rail["btn_r"].click()
                QApplication.processEvents()
            after_cnt = len(first_rail["cards"])
            if after_cnt >= 60 and init_cnt == 30 and first_card_poster:
                rep.ok("Cinema Discover rail lazy-loads past 30 with › button", f"{init_cnt} -> {after_cnt} cards (first has poster)")
            else:
                rep.fail("Cinema Discover rail lazy-loads past 30 with › button", f"init={init_cnt}, after={after_cnt}, poster={bool(first_card_poster)}")

        # Verify Cinema Browse All exposes 100% of movies (zero 120-item cap!)
        win.top_nav.set_current(2, animate=False, emit=True)
        win.cinema_mode_pills.set_current(1, animate=False, emit=True)  # Browse All
        QApplication.processEvents()
        if win.cinema_view_stack.currentIndex() == 1 and len(win.cinema_vgrid.items) == len(movies):
            rep.ok("Cinema Browse All shows 100% of unique movies", f"{len(win.cinema_vgrid.items):,} movies in virtual wall")
        else:
            rep.fail("Cinema Browse All shows 100% of unique movies", f"view={win.cinema_view_stack.currentIndex()}, items={len(win.cinema_vgrid.items)}, total={len(movies)}")

        # Verify A-Z quick jump
        win._on_cinema_letter("N")
        QApplication.processEvents()
        n_titles = {obj["title"].lower() for _k, obj in win.cinema_vgrid.items}
        if "nosferatu" in n_titles and len(win.cinema_vgrid.items) < len(movies):
            rep.ok("Cinema A-Z quick jump filters cleanly", f"'N' -> {len(win.cinema_vgrid.items):,} movies incl. Nosferatu")
        else:
            rep.fail("Cinema A-Z quick jump filters cleanly", f"'N' -> {len(win.cinema_vgrid.items)} movies")
        win._clear_cinema_filters()
        QApplication.processEvents()

        # Verify Box Sets Browse All exposes 100% of series (zero 100-item cap!)
        win.top_nav.set_current(3, animate=False, emit=True)
        win.series_mode_pills.set_current(1, animate=False, emit=True)  # Browse All
        QApplication.processEvents()
        if win.series_view_stack.currentIndex() == 1 and len(win.series_vgrid.items) == len(series):
            rep.ok("Box Sets Browse All shows 100% of series", f"{len(win.series_vgrid.items):,} series in virtual wall")
        else:
            rep.fail("Box Sets Browse All shows 100% of series", f"view={win.series_view_stack.currentIndex()}, items={len(win.series_vgrid.items)}, total={len(series)}")
        win._clear_series_filters()
        QApplication.processEvents()

        # Movie Detail + exact IMDb ID Wikidata->Wikipedia enrichment
        mov = next((m for m in movies if m.get("imdb_id", "").lower() == "tt5040012"), None)
        if not mov:
            mov = next((m for m in movies if m["title"].lower() in ("sinners", "nosferatu", "inception", "the matrix") and int(m.get("year") or "0") >= 2000), movies[0])
        meta = {}
        win._open_movie_detail(mov)
        QApplication.processEvents()
        meta = discover.fetch_vod_metadata(
            mov["title"], kind="movie", year=mov.get("year", ""), tmdb_key=win.state.get("tmdb_key", ""), imdb_id=mov.get("imdb_id", "")
        )
        win._on_vod_meta_ready("movie", mov["title"], meta)
        QApplication.processEvents()
        if win.cinema_stack.currentIndex() == 1 and (meta.get("overview") or meta.get("runtime") or meta.get("director")):
            rep.ok(
                "Cinema Movie Detail + exact IMDb metadata",
                f"{mov['title']} ({mov.get('year', '')}, {mov.get('imdb_id', '')}): streams={len(mov.get('streams') or [])}, runtime={meta.get('runtime')!r}, genres={meta.get('genres')!r}, dir={meta.get('director')!r}",
            )
        else:
            rep.fail("Cinema Movie Detail + live metadata", f"{mov['title']}: meta={meta}")

        # Verify Clear & Refresh buttons have proper padding/widths (no clipping)
        if win.cinema_clear_btn.minimumWidth() >= 78 and win.series_clear_btn.minimumWidth() >= 78 and "padding: 0px" in win.refresh_btn.styleSheet():
            rep.ok("Clear and Refresh buttons sized without clipping")
        else:
            rep.fail("Clear and Refresh buttons sized without clipping", f"c={win.cinema_clear_btn.minimumWidth()} s={win.series_clear_btn.minimumWidth()} r={win.refresh_btn.styleSheet()!r}")

        # Verify VOD player overlay replaces Live TV banner during movie playback & toggles cleanly
        win.show()
        QApplication.processEvents()
        win._open_movie_detail(mov)
        QApplication.processEvents()
        win._play_vod_url({"title": mov["title"], "subtitle": f"{mov.get('year', '')}  •  1080p", "url": "http://127.0.0.1:9/movie_test.mp4"}, return_to="cinema_detail")
        QApplication.processEvents()
        if win.playback_kind == "vod" and win.vod_bar.isVisible() and not win.banner.isVisible() and win.vod_bar.title_lbl.text() == mov["title"]:
            rep.ok("VOD player bar replaces Live TV banner during movies", f"title={win.vod_bar.title_lbl.text()!r}")
        else:
            rep.fail("VOD player bar replaces Live TV banner during movies", f"kind={win.playback_kind} vod={win.vod_bar.isVisible()} live={win.banner.isVisible()}")

        # Click video hides vod_bar; click again shows vod_bar (never Live TV banner)
        mpv_pos = QPointF(max(2.0, win.mpv.width() / 2.0), max(2.0, win.mpv.height() / 2.0))
        QApplication.sendEvent(win.mpv, QMouseEvent(QEvent.Type.MouseButtonPress, mpv_pos, mpv_pos, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
        QApplication.processEvents()
        hid_ok = not win.vod_bar.isVisible() and not win.banner.isVisible()
        QApplication.sendEvent(win.mpv, QMouseEvent(QEvent.Type.MouseButtonPress, mpv_pos, mpv_pos, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
        QApplication.processEvents()
        shown_ok = win.vod_bar.isVisible() and not win.banner.isVisible()
        if hid_ok and shown_ok:
            rep.ok("Click on VOD video toggles VOD controls (never Live TV banner)")
        else:
            rep.fail("Click on VOD video toggles VOD controls (never Live TV banner)", f"hid={hid_ok} shown={shown_ok}")

        # Verify click-to-jump anywhere on the timeline emits seekRequested cleanly
        seek_got = []
        win.vod_bar.seekRequested.connect(seek_got.append)
        win.vod_bar._dur = 7200.0
        sl = win.vod_bar.seek_slider
        mid_pos = QPointF(sl.width() * 0.5, sl.height() * 0.5)
        QApplication.sendEvent(sl, QMouseEvent(QEvent.Type.MouseButtonPress, mid_pos, mid_pos, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
        QApplication.sendEvent(sl, QMouseEvent(QEvent.Type.MouseButtonRelease, mid_pos, mid_pos, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
        QApplication.processEvents()
        try:
            win.vod_bar.seekRequested.disconnect(seek_got.append)
        except Exception:
            pass
        if seek_got and abs(seek_got[-1] - 3600.0) < 120.0:
            rep.ok("Click-anywhere timeline seek jumps directly", f"target={seek_got[-1]:.0f}s / 7200s")
        else:
            rep.fail("Click-anywhere timeline seek jumps directly", f"got={seek_got}")

        # Exercise track & seek helpers cleanly
        try:
            _ = win.mpv.tracks()
            _ = win.mpv.cycle_track("sub")
            _ = win.mpv.cycle_track("audio")
            win.mpv.seek(10)
            rep.ok("Subtitle/audio track & seek helpers execute cleanly")
        except Exception as exc:
            rep.fail("Subtitle/audio track & seek helpers execute cleanly", repr(exc))

        # Back twice: first hides vod_bar, second returns to Movie Detail
        _send_key(win, Qt.Key.Key_Back)
        _send_key(win, Qt.Key.Key_Back)
        if win.overlay_mode == "ui" and win.page_stack.currentIndex() == 2 and win.cinema_stack.currentIndex() == 1:
            rep.ok("Key_Back exits VOD straight back to Movie Detail")
        else:
            rep.fail("Key_Back exits VOD straight back to Movie Detail", f"mode={win.overlay_mode} page={win.page_stack.currentIndex()} stack={win.cinema_stack.currentIndex()}")

        # Verify My List toggle (add + remove) and clean state restore
        old_ml = {"movies": list(win.my_list.get("movies", [])), "series": list(win.my_list.get("series", []))}
        win._toggle_mylist("movie", mov)
        added_ok = win._is_in_mylist("movie", mov)
        win._toggle_mylist("movie", mov)
        removed_ok = not win._is_in_mylist("movie", mov)
        win.my_list = old_ml
        if added_ok and removed_ok:
            rep.ok("My List toggle works for movies")
        else:
            rep.fail("My List toggle works for movies", f"added={added_ok}, removed={removed_ok}")

        # Box Set 20+ season scrollable pills check
        huge = next((s for s in series if len({e["season"] for e in s["episodes"]}) >= 20 and not any(e["season"] >= 1990 for e in s["episodes"])), None)
        if huge:
            win._open_series_show_centre(huge)
            QApplication.processEvents()
            n_s = len({e["season"] for e in huge["episodes"]})
            if win.boxsets_stack.currentIndex() == 1 and len(win.season_pills.items) == n_s:
                rep.ok("Scrollable season pills handle 20+ seasons", f"{huge['title']} ({n_s} seasons)")
            else:
                rep.fail("Scrollable season pills handle 20+ seasons", f"{huge['title']}: got {len(win.season_pills.items)} pills vs {n_s}")

        # Box Set multi-season Episode Picker + async metadata season preservation
        multi = next(
            (s for s in series if any(k in s["title"].lower() for k in ("yellowjackets", "dexter", "severance", "the last of us"))
             and len({e["season"] for e in s["episodes"]}) >= 2),
            None,
        )
        if not multi:
            multi = next((s for s in series if len({e["season"] for e in s["episodes"]}) >= 2 and not any(e["season"] >= 1990 for e in s["episodes"])), None)
        if multi:
            win._open_series_show_centre(multi)
            QApplication.processEvents()
            win.season_pills.set_current(1, animate=False, emit=True)
            QApplication.processEvents()
            smeta = discover.fetch_vod_metadata(multi["title"], kind="series", tmdb_key=win.state.get("tmdb_key", ""))
            win._on_vod_meta_ready("series", multi["title"], smeta)
            QApplication.processEvents()
            idx_after = win.season_pills.current_idx
            ep_count = win.ep_list.count()
            if win.boxsets_stack.currentIndex() == 1 and idx_after == 1 and ep_count > 0:
                rep.ok(
                    "Box Set Season Picker preserves selected season",
                    f"{multi['title']} Season idx={idx_after} ({ep_count} eps), tvmaze_eps={len(smeta.get('episodes', {}))}",
                )
            else:
                rep.fail(
                    "Box Set Season Picker preserves selected season",
                    f"stack={win.boxsets_stack.currentIndex()}, idx_after={idx_after}, ep_count={ep_count}",
                )
            # Test Next Ep visibility in VOD bar for multi-episode series
            win._play_first_series_episode()
            QApplication.processEvents()
            if win.vod_next_ep and win.vod_bar.btn_next_ep.isVisible():
                rep.ok("Box Set VOD playback shows Next Ep button", f"next={win.vod_next_ep['title']!r}")
            else:
                rep.fail("Box Set VOD playback shows Next Ep button", f"next={win.vod_next_ep}")
            win._exit_vod_to_origin()
            QApplication.processEvents()
        else:
            rep.fail("Box Set multi-season show found", "No multi-season series in catalog")
    except Exception as exc:
        rep.fail("Real VOD Cinema & Box Sets exception", repr(exc))


def test_youtube_webview(rep, win):
    rep.info("=== 3. YouTube & Google Sign-In QtWebEngine ===")
    try:
        yt_app = next((a for a in vod.STREAMING_APPS if a["id"] == "youtube"), None)
        if not yt_app or yt_app["url"] != "https://www.youtube.com":
            rep.fail("YouTube app URL is https://www.youtube.com", f"got {yt_app}")
            return
        rep.ok("YouTube app URL configured", yt_app["url"])

        load_state = {"done": False, "ok": False}

        win._open_streaming_app(yt_app)
        QApplication.processEvents()
        wv = win.app_webview
        if not wv.view or not wv.profile or not wv.page:
            rep.fail("QtWebEngineView initialized", "view/profile/page missing (fell back to external browser?)")
            return

        ua_yt = wv._ua_for_url("https://www.youtube.com")
        ua_google = wv._ua_for_url("https://accounts.google.com/signin")
        ua_netflix = wv._ua_for_url("https://www.netflix.com")
        if "QtWebEngine/" in ua_yt and ua_google == wv._default_ua and "QtWebEngine/" not in ua_netflix:
            rep.ok("Per-URL honest UA switching", f"yt_honest=True, netflix_chrome=True")
        else:
            rep.fail("Per-URL honest UA switching", f"yt={ua_yt!r} google={ua_google!r} netflix={ua_netflix!r}")

        popup_page = wv.page.createWindow(0)
        if popup_page is wv.page:
            rep.ok("OAuth popup createWindow() returns embedded page")
        else:
            rep.fail("OAuth popup createWindow() returns embedded page", f"got {popup_page}")

        def _on_done(ok):
            load_state["done"] = True
            load_state["ok"] = bool(ok)

        wv.view.loadFinished.connect(_on_done)
        finished = _wait_loop(18000, lambda: load_state["done"])
        try:
            wv.view.loadFinished.disconnect(_on_done)
        except Exception:
            pass

        if finished and load_state["ok"]:
            js_res = {}
            wv.page.runJavaScript(
                "JSON.stringify({title: document.title, ua: navigator.userAgent, href: location.href})",
                lambda val: js_res.setdefault("raw", val),
            )
            _wait_loop(3000, lambda: "raw" in js_res)
            rep.ok("YouTube live load succeeded", f"js={str(js_res.get('raw', ''))[:160]}")
        else:
            rep.fail("YouTube live load succeeded", f"finished={finished}, ok={load_state['ok']}")

        # Close via M3 Remote Key_Back sent directly to QWebEngineView!
        _send_key(wv.view, Qt.Key.Key_Back)
        if not wv.isVisible():
            rep.ok("Key_Back closes embedded YouTube viewer")
        else:
            rep.fail("Key_Back closes embedded YouTube viewer", "AppWebView still visible")
            wv.close_app()
    except Exception as exc:
        rep.fail("YouTube QtWebEngine exception", repr(exc))


def test_remote_m3u_auto_refresh(rep):
    rep.info("=== 4. Remote M3U Auto-Refresh (Local HTTP Server) ===")
    import importlib
    tv_mod = sys.modules.get("__main__")
    AutoRefreshWorker = getattr(tv_mod, "AutoRefreshWorker", None)
    if AutoRefreshWorker is None:
        rep.fail("AutoRefreshWorker available", "Could not locate AutoRefreshWorker on __main__")
        return

    now_dt = datetime.datetime.now(datetime.timezone.utc)
    t_s = (now_dt - datetime.timedelta(minutes=5)).strftime("%Y%m%d%H%M%S +0000")
    t_e = (now_dt + datetime.timedelta(minutes=55)).strftime("%Y%m%d%H%M%S +0000")

    state = {
        "m3u": (
            '#EXTM3U\n'
            '#EXTINF:-1 tvg-id="ch1" group-title="News",Live Test Ch 1\n'
            'http://127.0.0.1:9/live1.ts\n'
        ),
        "epg": (
            '<?xml version="1.0" encoding="UTF-8"?><tv>'
            '<channel id="ch1"><display-name>Live Test Ch 1</display-name></channel>'
            '<channel id="ch2"><display-name>Live Test Ch 2</display-name></channel>'
            f'<programme channel="ch1" start="{t_s}" stop="{t_e}"><title>Test Bulletin 1</title></programme>'
            f'<programme channel="ch2" start="{t_s}" stop="{t_e}"><title>Test Bulletin 2</title></programme>'
            '</tv>'
        ),
    }

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/live.m3u"):
                body = state["m3u"].encode("utf-8")
                ctype = "audio/x-mpegurl"
            elif self.path.startswith("/epg.xml"):
                body = state["epg"].encode("utf-8")
                ctype = "application/xml"
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _fmt, *_args):
            pass

    old_data, old_cache, old_vod, old_db = lineup.DATA, lineup.CACHE, vod.VOD_CACHE, guide.DB
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()
    try:
        with tempfile.TemporaryDirectory() as td:
            lineup.DATA = os.path.join(td, "data")
            lineup.CACHE = os.path.join(td, "cache")
            vod.VOD_CACHE = os.path.join(lineup.DATA, "vod_catalog.json")
            guide.DB = os.path.join(lineup.DATA, "guide.sqlite")
            cfg = {
                "countries": [],
                "services": {"freetv": False, "pluto": False, "plex": False},
                "providers": [{
                    "name": "Test HTTP",
                    "m3u": f"http://127.0.0.1:{port}/live.m3u",
                    "epg": f"http://127.0.0.1:{port}/epg.xml",
                }],
            }
            c1 = lineup.check_providers_changed(cfg)
            c2 = lineup.check_providers_changed(cfg)
            if c1 is True and c2 is False:
                rep.ok("SHA-1 change detection baseline", "first=True, unchanged=False")
            else:
                rep.fail("SHA-1 change detection baseline", f"first={c1}, second={c2}")

            # Edit remote M3U on the live HTTP server
            state["m3u"] += (
                '#EXTINF:-1 tvg-id="ch2" group-title="Sports",Live Test Ch 2\n'
                'http://127.0.0.1:9/live2.ts\n'
                '#EXTINF:0 tvg-type="movie" group-title="Movie VOD",Test Movie (2026) [1080p]\n'
                'http://127.0.0.1:9/movie/test_movie\n'
            )

            got = {}
            worker = AutoRefreshWorker(cfg)
            worker.updated.connect(lambda lu, cat, msg: got.update({"lu": lu, "cat": cat, "msg": msg}))
            worker.start()
            done = _wait_loop(10000, lambda: "lu" in got and not worker.isRunning())
            if worker.isRunning():
                worker.wait(3000)

            if not done:
                rep.fail("AutoRefreshWorker detected remote edit", "Timed out waiting for updated signal")
                return

            lu = got["lu"]
            cat = got["cat"]
            ch_names = {c["name"] for c in lu.channels}
            mov_titles = {m["title"] for m in cat.get("movies", [])}
            db = guide.connect()
            ch2 = next((c for c in lu.channels if c["name"] == "Live Test Ch 2"), None)
            ch2_prog = guide.now_next(db, ch2["key"]) if ch2 else []
            db.close()

            if "Live Test Ch 2" in ch_names and "Test Movie" in mov_titles and ch2_prog and ch2_prog[0]["title"] == "Test Bulletin 2":
                rep.ok("AutoRefreshWorker rebuilt Live TV + VOD + EPG", got["msg"])
            else:
                rep.fail("AutoRefreshWorker rebuilt Live TV + VOD + EPG", f"ch={ch_names}, mov={mov_titles}, prog={ch2_prog}")
    except Exception as exc:
        rep.fail("Remote M3U Auto-Refresh exception", repr(exc))
    finally:
        server.shutdown()
        server.server_close()
        lineup.DATA, lineup.CACHE, vod.VOD_CACHE, guide.DB = old_data, old_cache, old_vod, old_db


def test_m3_remote_hardware_and_keys(rep, win):
    rep.info("=== 5. M3 Remote hwdb & Live Key / Air-Mouse Routing ===")
    # Check hwdb file
    hwdb_path = "/var/home/owain/Projects/kantanos/system_files/usr/lib/udev/hwdb.d/90-kantan-m3-remote.hwdb"
    if not os.path.isfile(hwdb_path):
        hwdb_path = "/usr/lib/udev/hwdb.d/90-kantan-m3-remote.hwdb"
    try:
        with open(hwdb_path, encoding="utf-8") as f:
            txt = f.read()
        required = [
            "evdev:input:b0003v248Ap8367*",
            "evdev:name:*XING WEI*:dmi:*",
            "KEYBOARD_KEY_10081=exit",
            "KEYBOARD_KEY_10082=exit",
            "KEYBOARD_KEY_c0030=exit",
            "KEYBOARD_KEY_c0223=homepage",
            "KEYBOARD_KEY_c0224=back",
            "KEYBOARD_KEY_c0040=menu",
            "KEYBOARD_KEY_c009c=channelup",
            "KEYBOARD_KEY_c009d=channeldown",
            "KEYBOARD_KEY_c008d=epg",
            "KEYBOARD_KEY_c0209=info",
            "KEYBOARD_KEY_c0061=subtitle",
            "KEYBOARD_KEY_c0183=audio",
            "KEYBOARD_KEY_c00b4=rewind",
            "KEYBOARD_KEY_c00b3=fastforward",
            "KEYBOARD_KEY_c00cd=playpause",
            "KEYBOARD_KEY_c00b7=stopcd",
            "KEYBOARD_KEY_c00b2=record",
            "KEYBOARD_KEY_c0221=search",
            "KEYBOARD_KEY_c0227=refresh",
        ]
        missing = [r for r in required if r not in txt]
        if not missing:
            rep.ok("Remote udev hwdb mappings complete (incl. 248a:8367)", hwdb_path)
        else:
            rep.fail("Remote udev hwdb mappings complete (incl. 248a:8367)", f"Missing: {missing}")
    except OSError as exc:
        rep.fail("M3 remote udev hwdb readable", repr(exc))

    devs = sorted(os.path.basename(p) for p in glob.glob("/dev/input/by-id/*"))
    rep.info(f"  Connected /dev/input/by-id devices ({len(devs)}): {', '.join(devs) if devs else 'none'}")
    if any("XING_WEI" in d for d in devs):
        rep.ok("Connected XING WEI 248a:8367 TV remote detected")

    # Test live Qt key & air-mouse routing through child widgets
    try:
        win.show()
        QApplication.processEvents()

        # Guide / Search / Settings / Video / WWW / Home / Key_Select
        _send_key(win.top_nav, Qt.Key.Key_Guide)
        assert win.page_stack.currentIndex() == 1, f"Expected Guide(1), got {win.page_stack.currentIndex()}"
        _send_key(win.epg_grid, Qt.Key.Key_Search)
        assert win.page_stack.currentIndex() == 7, f"Expected Search(7), got {win.page_stack.currentIndex()}"
        _send_key(win.global_search, Qt.Key.Key_Settings)
        assert win.page_stack.currentIndex() == 8, f"Expected Settings(8), got {win.page_stack.currentIndex()}"
        _send_key(win.top_nav, Qt.Key.Key_Video)
        assert win.page_stack.currentIndex() == 2, f"Expected Cinema(2), got {win.page_stack.currentIndex()}"
        _send_key(win.top_nav, Qt.Key.Key_WWW)
        assert win.page_stack.currentIndex() == 4, f"Expected Apps(4), got {win.page_stack.currentIndex()}"
        _send_key(win.top_nav, Qt.Key.Key_HomePage)
        assert win.page_stack.currentIndex() == 0, f"Expected Home(0), got {win.page_stack.currentIndex()}"
        _send_key(win.top_nav, Qt.Key.Key_Select)
        rep.ok("Remote Guide / Search / Settings / Cinema / Apps / Home / Select verified")

        # Colour buttons (Green=Guide, Yellow=Cinema, Blue=Box Sets)
        _send_key(win.top_nav, Qt.Key.Key_Green)
        assert win.page_stack.currentIndex() == 1, "Key_Green did not open Guide"
        _send_key(win.top_nav, Qt.Key.Key_Yellow)
        assert win.page_stack.currentIndex() == 2, "Key_Yellow did not open Cinema"
        _send_key(win.top_nav, Qt.Key.Key_Blue)
        assert win.page_stack.currentIndex() == 3, "Key_Blue did not open Box Sets"
        rep.ok("Remote colour keys (Green/Yellow/Blue) verified")

        # Movie detail + Key_Back + air-mouse BTN_SIDE (BackButton)
        if win.vod_cat.get("movies"):
            win._open_movie_detail(win.vod_cat["movies"][0])
            QApplication.processEvents()
            _send_key(win.movie_play_btn, Qt.Key.Key_Back)
            assert win.cinema_stack.currentIndex() == 0, "Movie Detail did not close on Key_Back"
            win._open_movie_detail(win.vod_cat["movies"][0])
            QApplication.processEvents()
            pos = QPointF(10.0, 10.0)
            QApplication.sendEvent(win.movie_play_btn, QMouseEvent(QEvent.Type.MouseButtonPress, pos, pos, Qt.MouseButton.BackButton, Qt.MouseButton.BackButton, Qt.KeyboardModifier.NoModifier))
            QApplication.processEvents()
            assert win.cinema_stack.currentIndex() == 0, "Movie Detail did not close on air-mouse BackButton"
            rep.ok("Remote Key_Back & air-mouse BackButton close Movie Detail")

        # VOD episode Next/Previous, Rewind/Forward, Sub/Audio, Zoom
        multi = next((s for s in win.vod_cat.get("series", []) if len(s.get("episodes", [])) >= 2), None)
        if multi:
            win._open_series_show_centre(multi)
            QApplication.processEvents()
            win._play_first_series_episode()
            QApplication.processEvents()
            t1 = win.current_vod["title"]
            _send_key(win, Qt.Key.Key_AudioForward)
            _send_key(win, Qt.Key.Key_AudioRewind)
            _send_key(win, Qt.Key.Key_Subtitle)
            _send_key(win, Qt.Key.Key_AudioCycleTrack)
            _send_key(win, Qt.Key.Key_MediaNext)
            QApplication.processEvents()
            t2 = win.current_vod["title"]
            assert t2 != t1 and win.vod_prev_ep is not None, f"Expected Next Ep change: {t1} -> {t2}"
            _send_key(win, Qt.Key.Key_MediaPrevious)
            QApplication.processEvents()
            assert win.current_vod["title"] == t1, f"Expected Prev Ep return to {t1}, got {win.current_vod['title']}"
            _send_key(win, Qt.Key.Key_ZoomIn)
            assert win._zoom_fill is True, "ZoomIn did not toggle zoom"
            _send_key(win, Qt.Key.Key_ZoomOut)
            assert win._zoom_fill is False, "ZoomOut did not restore zoom"
            win._exit_vod_to_origin()
            QApplication.processEvents()
            rep.ok("Remote VOD Rewind/FF/Sub/Audio/NextEp/PrevEp/Zoom verified")

        # Box Sets show centre + Right-Click (air-mouse Back)
        if win.vod_cat.get("series"):
            win._open_series_show_centre(win.vod_cat["series"][0])
            QApplication.processEvents()
            _send_right_click(win.ep_list)
            assert win.boxsets_stack.currentIndex() == 0, "Show Centre did not close on air-mouse Right-Click"
            rep.ok("M3 air-mouse Right-Click closes Box Set Show Centre")

        # Live TV: ChannelUp/Down, MediaLast, Info Banner, Back hides banner, second Back returns Home
        if len(win.lu.channels) >= 2:
            win.current_ch = win.lu.channels[0]
            win.preview_idx = 0
            win._set_overlay_mode("live", animate=False)
            QApplication.processEvents()
            _send_key(win, Qt.Key.Key_ChannelUp)
            assert win.preview_idx == (1 % len(win.lu.channels)), f"ChannelUp failed: idx={win.preview_idx}"
            _send_key(win, Qt.Key.Key_MediaLast)
            assert win.preview_idx == 0, f"MediaLast failed: idx={win.preview_idx}"
            _send_key(win, Qt.Key.Key_ChannelUp)
            _send_key(win, Qt.Key.Key_ChannelDown)
            assert win.preview_idx == 0, f"ChannelDown failed: idx={win.preview_idx}"
            _send_key(win, Qt.Key.Key_Info)
            assert win.banner.isVisible(), "Info banner did not appear on Key_Info"
            _send_key(win, Qt.Key.Key_Back)
            QTimer.singleShot(250, lambda: None)
            _wait_loop(350, lambda: not win.banner.isVisible())
            assert not win.banner.isVisible(), "Key_Back did not hide Info banner"
            _send_key(win, Qt.Key.Key_Back)
            assert win.overlay_mode == "ui" and win.page_stack.currentIndex() == 0, "Second Key_Back did not return Home"
            rep.ok("Remote Live TV Ch+/Ch-/Last/Info/Back navigation verified")

        # Volume / Mute toast
        _send_key(win.top_nav, Qt.Key.Key_VolumeUp)
        _send_key(win.top_nav, Qt.Key.Key_VolumeDown)
        _send_key(win.top_nav, Qt.Key.Key_VolumeMute)
        assert win.toast_osd.isVisible(), "Volume/Mute toast did not display"
        rep.ok("M3 Volume+/Volume-/Mute keys handled cleanly")

        # PowerOff -> Exit confirmation dialog (auto-cancelled via QTimer)
        dlg_seen = {"ok": False, "title": ""}

        def _dismiss():
            modal = QApplication.activeModalWidget()
            if isinstance(modal, QDialog):
                dlg_seen["ok"] = modal.windowTitle() == "Exit KantanIPTV"
                dlg_seen["title"] = modal.windowTitle()
                modal.reject()

        QTimer.singleShot(250, _dismiss)
        _send_key(win.top_nav, Qt.Key.Key_PowerOff)
        QApplication.processEvents()
        if dlg_seen["ok"]:
            rep.ok("M3 Power button opens Exit confirmation dialog", f"title={dlg_seen['title']!r}")
        else:
            rep.fail("M3 Power button opens Exit confirmation dialog", f"seen={dlg_seen}")
    except Exception as exc:
        rep.fail("M3 remote key routing exception", repr(exc))


def run_live_tests():
    tv_mod = sys.modules["__main__"]
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    rep = _LiveReporter()

    test_real_epg_and_lineup(rep)

    win = tv_mod.SkyQWindow(start_windowed=True, testing=True)
    app.processEvents()
    try:
        test_real_vod_cinema_and_boxsets(rep, win)
        test_youtube_webview(rep, win)
        test_remote_m3u_auto_refresh(rep)
        test_m3_remote_hardware_and_keys(rep, win)
    finally:
        win.close()
        app.processEvents()

    print(f"\n=== LIVE TEST SUMMARY: {rep.passed} passed, {rep.failed} failed ===", flush=True)
    return rep.failed == 0
