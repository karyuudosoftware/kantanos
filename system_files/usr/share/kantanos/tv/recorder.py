"""KantanIPTV: recordings (PVR).

The TV app writes what to record to schedule.json (one-off recordings and "every episode"
rules). The recorder service (kantanos-tv-recorder, running whenever someone is signed in)
reads it every few seconds, runs ffmpeg at the right times, keeps the PC awake while recording,
and writes what happened to status.json. Each file is written by one side only.
"""
import json
import os
import re
import signal
import subprocess
import sys
import time
import uuid

import lineup

SCHEDULE = os.path.join(lineup.DATA, "schedule.json")
STATUS = os.path.join(lineup.DATA, "status.json")
BEFORE, AFTER = 60, 180            # start a minute early, run three minutes over
FFMPEG = os.environ.get("KANTANOS_TV_FFMPEG", "ffmpeg")    # KantanIPTV.exe points this at its own copy

if os.name == "nt":
    _DETACH = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
else:
    _DETACH = {"start_new_session": True}


def _interrupt(p):
    """Asks ffmpeg to stop. Windows has no SIGINT for a windowless process; a .ts file
    is still playable when ffmpeg is simply ended."""
    if os.name == "nt":
        p.terminate()
    else:
        p.send_signal(signal.SIGINT)


# ---- Windows: the recorder runs as "KantanIPTV.exe --recorder" instead of a systemd service ---
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "KantanIPTV recorder"
OLD_RUN_NAME = "Watch TV recorder"          # before the rename
LOCK = os.path.join(lineup.DATA, "recorder.lock")


def _recorder_command():
    base = json.loads(os.environ.get("KANTANOS_TV_LAUNCH", "null") or "null") or [sys.executable]
    return base + ["--recorder"]


def ensure_windows_service():
    """Starts the recorder now (if it isn't running) and at every sign-in from now on,
    like the systemd user service does on KantanOS."""
    import subprocess as sp
    import winreg
    cmd = _recorder_command()
    line = " ".join(f'"{c}"' for c in cmd)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, line)
            try:
                winreg.DeleteValue(k, OLD_RUN_NAME)
            except OSError:
                pass
    except OSError:
        pass
    if not windows_recorder_running():
        sp.Popen(cmd, stdout=sp.DEVNULL, stderr=sp.DEVNULL, stdin=sp.DEVNULL,
                 creationflags=sp.CREATE_NO_WINDOW | sp.DETACHED_PROCESS | sp.CREATE_NEW_PROCESS_GROUP,
                 close_fds=True)


def windows_recorder_running():
    """True when another process holds the recorder lock."""
    import msvcrt
    os.makedirs(lineup.DATA, exist_ok=True)
    try:
        f = open(LOCK, "a+b")
    except OSError:
        return True
    try:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        return True
    f.seek(0)
    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    f.close()
    return False


def _hold_windows_lock():
    """Only one recorder at a time; the lock is held until the process ends."""
    import msvcrt
    os.makedirs(lineup.DATA, exist_ok=True)
    f = open(LOCK, "a+b")
    try:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        return None
    return f


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_schedule():
    s = _load(SCHEDULE, {})
    s.setdefault("items", [])
    s.setdefault("rules", [])
    return s


def load_status():
    return _load(STATUS, {})


# ---- what the TV app calls -----------------------------------------------------------------
def add(channel, title, start, stop, sub=""):
    s = load_schedule()
    for it in s["items"]:
        if it["key"] == channel["key"] and abs(it["start"] - start) < 120 and not it.get("cancelled"):
            return it
    it = {"id": uuid.uuid4().hex[:12], "key": channel["key"], "channel": channel["name"],
          "number": channel.get("number"), "title": title or channel["name"], "sub": sub or "",
          "start": int(start), "stop": int(stop), "streams": channel["streams"]}
    s["items"].append(it)
    _save(SCHEDULE, s)
    return it


def cancel(item_id):
    s = load_schedule()
    for it in s["items"]:
        if it["id"] == item_id:
            it["cancelled"] = True
    _save(SCHEDULE, s)


def forget(item_id, delete_file=False):
    s = load_schedule()
    st = load_status().get(item_id, {})
    if delete_file:
        for f in st.get("files", []):
            try:
                os.remove(f)
            except OSError:
                pass
    s["items"] = [it for it in s["items"] if it["id"] != item_id]
    _save(SCHEDULE, s)


def add_rule(channel, title):
    s = load_schedule()
    if not any(r["title"].lower() == title.lower() and r.get("key") == channel["key"] for r in s["rules"]):
        s["rules"].append({"title": title, "key": channel["key"], "channel": channel["name"]})
        _save(SCHEDULE, s)


def remove_rule(title, key):
    s = load_schedule()
    s["rules"] = [r for r in s["rules"] if not (r["title"].lower() == title.lower() and r.get("key") == key)]
    _save(SCHEDULE, s)


def state_of(item, status=None, now=None):
    """scheduled | recording | done | failed | cancelled | missed"""
    now = now or time.time()
    st = (status or load_status()).get(item["id"], {})
    if item.get("cancelled") and not st.get("files"):
        return "cancelled"
    if st.get("state") in ("recording", "done", "failed"):
        return st["state"]
    if item["stop"] + AFTER < now:
        return "missed"
    return "scheduled"


def file_name(item, folder):
    when = time.strftime("%Y-%m-%d %H.%M", time.localtime(item["start"]))
    name = f"{item['title']} - {item['channel']} - {when}"
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", name).strip()[:150]
    return os.path.join(folder, name + ".ts")


# ---- the recorder service ------------------------------------------------------------------
class Service:
    def __init__(self):
        self.running = {}          # id -> (Popen, item)
        self.inhibit = None
        self.status = load_status()
        self.last_rules = 0

    def log(self, *a):
        print(*a, flush=True)

    def set_state(self, item_id, **kw):
        self.status.setdefault(item_id, {}).update(kw)
        _save(STATUS, self.status)

    def expand_rules(self, sched):
        """Adds upcoming showings of every "every episode" rule from the guide."""
        if not sched["rules"] or time.time() - self.last_rules < 600:
            return sched
        self.last_rules = time.time()
        try:
            import guide
            lu = lineup.load_saved()
            db = guide.connect()
        except Exception as e:                       # noqa: BLE001 - guide trouble mustn't stop recordings
            self.log("rules:", e)
            return sched
        chans = {c["key"]: c for c in (lu.channels if lu else [])}
        changed = False
        for r in sched["rules"]:
            for p in guide.upcoming(db, r["title"], r.get("key")):
                c = chans.get(p["ch"])
                if not c or p["start"] > time.time() + 2 * 86400:
                    continue
                if any(it["key"] == c["key"] and abs(it["start"] - p["start"]) < 120 for it in sched["items"]):
                    continue
                sched["items"].append({"id": uuid.uuid4().hex[:12], "key": c["key"], "channel": c["name"],
                                       "number": c.get("number"), "title": p["title"], "sub": p["sub"],
                                       "start": p["start"], "stop": p["stop"], "streams": c["streams"], "rule": True})
                changed = True
        db.close()
        if changed:
            _save(SCHEDULE, sched)
        return sched

    def start(self, it, folder):
        os.makedirs(folder, exist_ok=True)
        st = self.status.get(it["id"], {})
        files = st.get("files", [])
        tries = st.get("tries", 0)
        streams = it.get("streams") or []
        if not streams:
            self.set_state(it["id"], state="failed", why="no stream")
            return
        s = streams[tries % len(streams)]          # after a failure, try the backup stream
        out = file_name(it, folder)
        if files:                                  # restarted after a drop: a new part, nothing overwritten
            out = out[:-3] + f" (part {len(files) + 1}).ts"
        secs = max(30, int(it["stop"] + AFTER - time.time()))
        cmd = [FFMPEG, "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
               "-user_agent", s.get("ua") or "Mozilla/5.0 (X11; Linux x86_64) KantanIPTV"]
        if s.get("ref"):
            cmd += ["-headers", f"Referer: {s['ref']}\r\n"]
        cmd += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_on_network_error", "1",
                "-reconnect_delay_max", "10", "-i", s["url"], "-t", str(secs),
                "-map", "0:v:0?", "-map", "0:a?", "-c", "copy", "-f", "mpegts", out]
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **_DETACH)
        self.running[it["id"]] = (p, it)
        self.set_state(it["id"], state="recording", files=files + [out], tries=tries, started=time.time())
        self.log("recording", it["title"], "->", out)

    def check_running(self, sched):
        ids = {it["id"]: it for it in sched["items"]}
        for item_id, (p, it) in list(self.running.items()):
            now_it = ids.get(item_id)
            if now_it is None or now_it.get("cancelled"):       # stopped from the TV app
                _interrupt(p)
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
                del self.running[item_id]
                self.set_state(item_id, state="done", stopped_early=True)
                continue
            if p.poll() is None:
                continue
            del self.running[item_id]
            err = p.stderr.read().decode(errors="replace")[-400:] if p.stderr else ""
            files = [f for f in self.status.get(item_id, {}).get("files", []) if os.path.exists(f)]
            got = sum(os.path.getsize(f) for f in files)
            if time.time() < it["stop"] - 30:           # ended early: the stream dropped
                tries = self.status.get(item_id, {}).get("tries", 0) + 1
                if tries < 20:
                    self.set_state(item_id, state="scheduled", tries=tries, files=files, why=err.strip()[-200:])
                    self.log("stream dropped, trying again:", it["title"], err.strip()[-120:])
                    continue
            self.set_state(item_id, state="done" if got > 200_000 else "failed", files=files,
                           why="" if got > 200_000 else (err.strip()[-200:] or "the channel sent nothing"))
        self.update_inhibit()

    def update_inhibit(self):
        """Keeps the PC from going to sleep while anything is being recorded."""
        if os.name == "nt":            # same thread every tick, so the request stays in force
            import ctypes
            ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
            want = bool(self.running)
            if want != bool(self.inhibit):
                ctypes.windll.kernel32.SetThreadExecutionState(
                    ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if want else 0))
                self.inhibit = want
            return
        if self.running and not self.inhibit:
            self.inhibit = subprocess.Popen(["systemd-inhibit", "--what=sleep:idle", "--who=KantanOS TV",
                                             "--why=Recording a TV programme", "--mode=block", "sleep", "infinity"],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif not self.running and self.inhibit:
            self.inhibit.terminate()
            self.inhibit = None

    def tick(self):
        cfg = lineup.load_config()
        folder = cfg.get("record_dir") or lineup.DEFAULTS["record_dir"]
        sched = self.expand_rules(load_schedule())
        self.status = load_status()
        self.check_running(sched)
        now = time.time()
        for it in sched["items"]:
            if it.get("cancelled") or it["id"] in self.running:
                continue
            st = self.status.get(it["id"], {})
            if st.get("state") in ("done", "failed"):
                continue
            if it["start"] - BEFORE <= now < it["stop"] + AFTER - 30:
                self.start(it, folder)
        self.update_inhibit()

    def run(self):
        if os.name == "nt":
            self._lock = _hold_windows_lock()
            if self._lock is None:
                return                     # another recorder is already running
        signal.signal(signal.SIGTERM, lambda *a: self.shutdown())
        self.log("KantanOS TV recorder ready")
        while True:
            try:
                self.tick()
            except Exception as e:                   # noqa: BLE001 - keep recording other things
                self.log("problem:", e)
            time.sleep(5)

    def shutdown(self):
        for item_id, (p, _it) in self.running.items():
            _interrupt(p)
            self.set_state(item_id, state="done", stopped_early=True)
        if self.inhibit and os.name != "nt":
            self.inhibit.terminate()
        sys.exit(0)


def self_test():
    it = {"title": "News: 6/7", "channel": "CBS", "start": 0}
    assert ":" not in os.path.basename(file_name(it, "/tmp")) and "/" not in os.path.basename(file_name(it, "/tmp"))
    assert state_of({"id": "x", "stop": 0}, {}, now=1000) == "missed"
    assert state_of({"id": "x", "stop": 5000}, {}, now=1000) == "scheduled"
    assert state_of({"id": "x", "stop": 5000, "cancelled": True}, {}, now=1000) == "cancelled"
    print("recorder self-test ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        Service().run()
