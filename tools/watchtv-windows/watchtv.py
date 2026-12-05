"""Watch TV for Windows: the KantanOS Watch TV app as a standalone WatchTV.exe.

The TV code is the KantanOS code itself (system_files/usr/libexec/kantanos/tv and
system_files/usr/share/kantanos/tv/*.py), copied in by build.ps1, so both stay identical.
This file only tells that code where the Windows pieces are:

  WatchTV.exe               the TV app (same keys and options as on KantanOS, e.g. --window)
  WatchTV.exe --recorder    the recorder (the KantanOS kantanos-tv-recorder service); the TV app
                            starts it and registers it to start at sign-in when something is
                            scheduled to record
  WatchTV.exe --self-test   the KantanOS self-tests
"""
import json
import os
import sys


def here():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def setup():
    base = here()
    exe_dir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else base
    os.environ["KANTANOS_TV_LIB"] = base
    for name, var in (("ffmpeg.exe", "KANTANOS_TV_FFMPEG"), ("libmpv-2.dll", "KANTANOS_TV_LIBMPV"),
                      ("watchtv.ico", "KANTANOS_TV_ICON")):
        for d in (base, exe_dir):
            p = os.path.join(d, name)
            if os.path.exists(p):
                os.environ[var] = p
                break
    if getattr(sys, "frozen", False):
        launch = [sys.executable]
    else:   # from source: run windowless with pythonw
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        launch = [pyw if os.path.exists(pyw) else sys.executable, os.path.abspath(__file__)]
    os.environ["KANTANOS_TV_LAUNCH"] = json.dumps(launch)
    if base not in sys.path:
        sys.path.insert(0, base)
    os.add_dll_directory(base)
    if exe_dir != base:
        os.add_dll_directory(exe_dir)


def run_recorder():
    import lineup
    import recorder
    os.makedirs(lineup.DATA, exist_ok=True)
    log = open(os.path.join(lineup.DATA, "recorder.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log
    if "--self-test" in sys.argv:
        recorder.self_test()
        return
    recorder.Service().run()


def main():
    setup()
    if "--recorder" in sys.argv:
        run_recorder()
        return
    if "--self-test" in sys.argv and getattr(sys, "frozen", False) and sys.stdout is None:
        # a windowed exe has no console: write the result next to the data instead
        import lineup
        os.makedirs(lineup.DATA, exist_ok=True)
        sys.stdout = sys.stderr = open(os.path.join(lineup.DATA, "self-test.log"), "w", encoding="utf-8")
    import kantanos_tv
    kantanos_tv.main()


if __name__ == "__main__":
    main()
