"""KantanIPTV: game controllers (Xbox and alike) as a remote.

Emits pressed(name) with name one of: up, down, left, right (d-pad or left stick, repeating
while held), a, b, x, y, lb, rb, view, menu. The TV app turns these into its usual keys.

Windows: XInput (any Xbox-style controller, wired or wireless). Linux: the controller's evdev
device (/dev/input/event*, which logind lets the signed-in person read), found again every
few seconds so a controller switched on later just works.
A press that arrives twice from two devices at once (Steam's virtual controller copying the
real one) counts once.
"""
import os
import struct
import sys
import time

from PySide6.QtCore import QObject, QSocketNotifier, QTimer, Signal

DIRS = ("up", "down", "left", "right")
REPEAT_FIRST, REPEAT_NEXT = 0.40, 0.11      # seconds, while a direction is held
TWIN = 0.08                                 # the same press from another device within this: ignored

# ---- Windows: XInput ----------------------------------------------------------------------
XI_BUTTONS = {0x0001: "up", 0x0002: "down", 0x0004: "left", 0x0008: "right", 0x0010: "menu",
              0x0020: "view", 0x0100: "lb", 0x0200: "rb", 0x1000: "a", 0x2000: "b", 0x4000: "x",
              0x8000: "y"}
XI_STICK = 20000

# ---- Linux: evdev codes -------------------------------------------------------------------
EV_KEY, EV_ABS = 0x01, 0x03
EV_BUTTONS = {0x130: "a", 0x131: "b", 0x133: "x", 0x134: "y", 0x136: "lb", 0x137: "rb",
              0x13a: "view", 0x13b: "menu", 0x220: "up", 0x221: "down", 0x222: "left", 0x223: "right"}
ABS_X, ABS_Y, ABS_HAT0X, ABS_HAT0Y = 0x00, 0x01, 0x10, 0x11
EVENT = struct.Struct("llHHi")               # struct input_event on 64-bit Linux


def stick_dirs(x, y, on=0.6):
    """Directions a stick points to; x and y run from -1 (left/up) to 1 (right/down)."""
    d = set()
    if x <= -on:
        d.add("left")
    elif x >= on:
        d.add("right")
    if y <= -on:
        d.add("up")
    elif y >= on:
        d.add("down")
    return d


class Gamepad(QObject):
    pressed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.held = {}              # direction -> next repeat time
        self.last = {}              # name -> (time, device)
        self.devs = {}              # Linux: path -> state
        self.rep = QTimer(self, interval=30, timeout=self._repeat)
        self.rep.start()
        if os.name == "nt":
            self._xi_init()
        elif sys.platform.startswith("linux"):
            self.scan = QTimer(self, interval=3000, timeout=self._ev_scan)
            self.scan.start()
            self._ev_scan()

    # shared -----------------------------------------------------------------------------
    def _press(self, name, dev):
        now = time.monotonic()
        t, d = self.last.get(name, (0, None))
        self.last[name] = (now, dev)
        if d is not None and d != dev and now - t < TWIN:
            return
        if name in DIRS:
            self.held[name] = now + REPEAT_FIRST
        self.pressed.emit(name)

    def _release(self, name):
        self.held.pop(name, None)

    def _set_dirs(self, dev, old, new):
        for n in new - old:
            self._press(n, dev)
        for n in old - new:
            self._release(n)
        return new

    def _repeat(self):
        if os.name == "nt":
            self._xi_poll()
        now = time.monotonic()
        for n, t in list(self.held.items()):
            if now >= t:
                self.held[n] = now + REPEAT_NEXT
                self.pressed.emit(n)

    # Windows ----------------------------------------------------------------------------
    def _xi_init(self):
        import ctypes
        from ctypes import wintypes as w

        class GAMEPAD(ctypes.Structure):
            _fields_ = [("buttons", w.WORD), ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                        ("lx", ctypes.c_short), ("ly", ctypes.c_short),
                        ("rx", ctypes.c_short), ("ry", ctypes.c_short)]

        class STATE(ctypes.Structure):
            _fields_ = [("packet", w.DWORD), ("pad", GAMEPAD)]

        self.xi = None
        for dll in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
            try:
                self.xi = getattr(ctypes.windll, dll).XInputGetState
                break
            except (OSError, AttributeError):
                continue
        self.xi_state = STATE()
        self.xi_ref = ctypes.byref(self.xi_state)
        self.xi_pads = {}           # slot -> (buttons, stick directions)
        self.xi_next_scan = 0

    def _xi_poll(self):
        if not self.xi:
            return
        now = time.monotonic()
        scan = now >= self.xi_next_scan            # empty slots are slow to ask: every 2 s
        if scan:
            self.xi_next_scan = now + 2
        for slot in range(4):
            if slot not in self.xi_pads and not scan:
                continue
            if self.xi(slot, self.xi_ref) != 0:
                if slot in self.xi_pads:
                    _b, dirs = self.xi_pads.pop(slot)
                    for n in dirs | {XI_BUTTONS[m] for m in XI_BUTTONS if _b & m and XI_BUTTONS[m] in DIRS}:
                        self._release(n)
                continue
            p = self.xi_state.pad
            old_b, old_d = self.xi_pads.get(slot, (p.buttons, set()))   # held at connect: not a press
            for m, n in XI_BUTTONS.items():
                if p.buttons & m and not old_b & m:
                    self._press(n, ("xi", slot))
                elif old_b & m and not p.buttons & m:
                    self._release(n)
            d = stick_dirs(p.lx / 32768, -p.ly / 32768)
            self.xi_pads[slot] = (p.buttons, self._set_dirs(("xi", slot), old_d, d))

    # Linux ------------------------------------------------------------------------------
    def _ev_scan(self):
        base = "/sys/class/input"
        try:
            names = os.listdir(base)
        except OSError:
            return
        for n in names:
            if not n.startswith("event"):
                continue
            path = "/dev/input/" + n
            if path in self.devs or not self._is_pad(os.path.join(base, n, "device", "capabilities", "key")):
                continue
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue
            st = {"fd": fd, "abs": self._ranges(fd), "x": 0.0, "y": 0.0, "hx": 0, "hy": 0,
                  "sdirs": set(), "hdirs": set()}
            st["note"] = QSocketNotifier(fd, QSocketNotifier.Type.Read, self)
            st["note"].activated.connect(lambda _s, p=path: self._ev_read(p))
            self.devs[path] = st

    @staticmethod
    def _is_pad(capfile):
        """True when the device has the south face button (BTN_SOUTH): game controllers only."""
        try:
            words = open(capfile).read().split()
        except OSError:
            return False
        bits = 0
        for wd in words:
            bits = (bits << 64) | int(wd, 16)
        return bool(bits >> 0x130 & 1)

    @staticmethod
    def _ranges(fd):
        import fcntl
        out = {}
        for code in (ABS_X, ABS_Y):
            req = (2 << 30) | (24 << 16) | (ord("E") << 8) | (0x40 + code)    # EVIOCGABS
            buf = bytearray(24)
            try:
                fcntl.ioctl(fd, req, buf)
            except OSError:
                continue
            _v, lo, hi = struct.unpack_from("iii", buf)
            if hi > lo:
                out[code] = (lo, hi)
        return out

    def _ev_read(self, path):
        st = self.devs.get(path)
        if not st:
            return
        try:
            data = os.read(st["fd"], EVENT.size * 64)
        except BlockingIOError:
            return
        except OSError:
            data = b""
        if not data:                        # unplugged
            st["note"].setEnabled(False)
            st["note"].deleteLater()
            os.close(st["fd"])
            for n in st["sdirs"] | st["hdirs"]:
                self._release(n)
            del self.devs[path]
            return
        for i in range(0, len(data) - EVENT.size + 1, EVENT.size):
            _s, _u, typ, code, val = EVENT.unpack_from(data, i)
            if typ == EV_KEY and code in EV_BUTTONS:
                if val == 1:
                    self._press(EV_BUTTONS[code], path)
                elif val == 0:
                    self._release(EV_BUTTONS[code])
            elif typ == EV_ABS and code in (ABS_HAT0X, ABS_HAT0Y):
                st["hx" if code == ABS_HAT0X else "hy"] = val
                d = stick_dirs(st["hx"], st["hy"], on=0.5)
                st["hdirs"] = self._set_dirs(path, st["hdirs"], d)
            elif typ == EV_ABS and code in st["abs"]:
                lo, hi = st["abs"][code]
                st["x" if code == ABS_X else "y"] = (2 * (val - lo) / (hi - lo)) - 1
                st["sdirs"] = self._set_dirs(path, st["sdirs"], stick_dirs(st["x"], st["y"]))


def self_test():
    assert stick_dirs(0, 0) == set()
    assert stick_dirs(-0.9, 0.1) == {"left"}
    assert stick_dirs(0.7, -0.8) == {"right", "up"}
    assert stick_dirs(-1, 0, on=0.5) == {"left"}
    caps = "0 0 0 0 0 0 0 0 0 0 7fdb000000000000 0 0 0 0"          # an Xbox pad's key bitmap
    import tempfile
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt") as f:
        f.write(caps)
    assert Gamepad._is_pad(f.name)
    with open(f.name, "w") as g:
        g.write("1000000000007 ff9f207ac14057ff febeffdfffefffff fffffffffffffffe")   # a keyboard
    assert not Gamepad._is_pad(f.name)
    os.unlink(f.name)
    print("gamepad self-test ok")


if __name__ == "__main__":
    self_test()
