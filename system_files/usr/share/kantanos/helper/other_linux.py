#!/usr/bin/python3
"""Commands from other kinds of Linux (Ubuntu, Arch, openSUSE…) found on the internet, put into
plain words with the KantanOS way to do the same thing. Nothing here runs a command: it only
says what one means and which KantanOS window does the job (the Helper shows buttons for those).

Used by the Helper ("Got a command from the internet?") and, in a terminal, by
/usr/libexec/kantanos/shims/not-here when someone types apt, snap, pacman and the like.

  other_linux.py --terminal COMMAND [ARGS…]   explain one typed command, open the right window
  other_linux.py --self-test                  prints "ok"
"""
import os
import re
import shlex
import subprocess
import sys

STORE = ("the App Store on the dock, which finds apps by name (apps like NordVPN too) "
         "and installs them the safe way")
UPDATES = "KantanOS updates itself every day, apps included. To update now, open Updates in the app menu."

APT = {"apt", "apt-get", "aptitude", "nala"}
ARCH = {"pacman", "yay", "paru"}
SYSTEMS = {"apt": "Ubuntu and Debian", "snap": "Ubuntu", "pacman": "Arch Linux", "zypper": "openSUSE",
           "dpkg": "Ubuntu and Debian", "yum": "older Fedora and Red Hat", "dnf": "Fedora",
           "add-apt-repository": "Ubuntu", "apt-key": "Ubuntu and Debian", "emerge": "Gentoo"}


def system_of(cmd):
    if cmd in APT:
        return SYSTEMS["apt"]
    if cmd in ARCH:
        return SYSTEMS["pacman"]
    return SYSTEMS.get(cmd, "another kind of Linux")


def words_of(line):
    line = re.sub(r"^\s*[$#>]\s*", "", line.strip())
    try:
        words = shlex.split(line, comments=True)
    except ValueError:
        words = line.split()
    while words and words[0] in ("sudo", "doas", "pkexec"):
        words = words[1:]
        while words and words[0].startswith("-"):
            words = words[1:]
    return words


def explain(line):
    """One command → {"kind", "said", "kantanos", "action", "names"}; kind "unknown" when it
    isn't one of the commands this knows (the Helper then asks its AI to explain it)."""
    words = words_of(line)
    out = {"kind": "unknown", "command": line.strip(), "said": "", "kantanos": "", "action": None, "names": []}
    if not words:
        return out
    cmd, args = os.path.basename(words[0]), words[1:]
    plain = [a for a in args if not a.startswith("-")]
    flags = "".join(a for a in args if a.startswith("-") and not a.startswith("--"))
    sub = plain[0] if plain else ""
    names = plain[1:]
    where = system_of(cmd)

    def install(pkgs, what=None):
        out.update(kind="install", names=pkgs, action="install" if pkgs else "store",
                   said=what or f"This installs {', '.join(pkgs) or 'an app'} on {where}.",
                   kantanos=f"On KantanOS, install apps with {STORE}. The name can be a little "
                            "different here, so search for the app's name rather than the package.")

    def update():
        out.update(kind="update", action="update", said=f"This updates the system on {where}.", kantanos=UPDATES)

    def remove(pkgs):
        out.update(kind="remove", names=pkgs, action="store",
                   said=f"This removes {', '.join(pkgs) or 'an app'} on {where}.",
                   kantanos="On KantanOS, remove an app in the app store (Installed), or right-click it in "
                            "the app menu and choose to uninstall it.")

    if cmd in APT:
        if sub == "install":
            debs = [n for n in names if n.endswith(".deb")]
            install([n for n in names if not n.endswith(".deb")] if not debs else [],
                    f"This installs a .deb file, a package made for {where}." if debs else None)
        elif sub in ("update", "upgrade", "full-upgrade", "dist-upgrade"):
            update()
        elif sub in ("remove", "purge", "autoremove"):
            remove(names)
        elif sub in ("search", "show", "list", "policy"):
            out.update(kind="search", action="store", said=f"This looks up apps on {where}.",
                       kantanos=f"On KantanOS, look for apps in {STORE}.")
    elif cmd == "snap":
        if sub == "install":
            install(names)
        elif sub in ("refresh",):
            update()
        elif sub == "remove":
            remove(names)
    elif cmd in ARCH:
        if "S" in flags and ("u" in flags or "y" in flags) and not plain:
            update()
        elif "S" in flags and plain:
            install(plain)
        elif "R" in flags:
            remove(plain)
    elif cmd == "zypper":
        if sub in ("in", "install"):
            install(names)
        elif sub in ("up", "update", "dup", "dist-upgrade", "ref", "refresh"):
            update()
        elif sub in ("rm", "remove"):
            remove(names)
    elif cmd in ("dnf", "dnf5", "yum"):
        if sub in ("install", "in"):
            install(names, f"This installs {', '.join(names) or 'an app'} on Fedora, which KantanOS is "
                           "built on. Typing it in a terminal here works too: KantanOS installs it its own way.")
        elif sub in ("update", "upgrade", "up", "distro-sync"):
            update()
        elif sub in ("remove", "erase"):
            remove(names)
    elif cmd == "dpkg" and any(a in ("-i", "--install") for a in args):
        install([], f"This installs a .deb file, a package made for {where}.")
        out["kantanos"] = ("On KantanOS, double-click the .deb file instead: it installs in a window, "
                           f"no typing needed. Or look for the app in {STORE}.")
    elif re.search(r"\b(curl|wget)\b.*\|\s*(sudo\s+)?(ba|z)?sh\b", line) or (
            cmd in ("sh", "bash") and plain and plain[0].endswith((".sh", ".run"))):
        out.update(kind="script", action="store",
                   said="This downloads or runs a setup program, which can change anything on the PC.",
                   kantanos=f"On KantanOS, look for the app in {STORE} first. If it isn't there, save the setup "
                            "program (.sh or .run file) and double-click it: KantanOS asks first, then runs it "
                            "in its hidden Ubuntu helper, away from the system itself.")
    elif cmd == "add-apt-repository" or (cmd == "apt-key") or "sources.list" in line:
        out.update(kind="source", action="store",
                   said=f"This adds a software source (a “repository” or PPA) to {where}.",
                   kantanos="KantanOS doesn't use these. To get the app, type its name into “Install "
                            "other apps” in the app menu: it finds the right source itself.")
    elif cmd in ("flatpak", "brew", "distrobox", "toolbox", "rpm-ostree", "ujust"):
        out.update(kind="works", said="This kind of command works on KantanOS as it is.",
                   kantanos="If it's from a guide you trust, it can be typed in a terminal here.")
    elif cmd in ("systemctl", "journalctl", "nmcli", "lsblk", "lspci", "lsusb", "uname", "free", "df"):
        out.update(kind="works", said="This command is the same on most kinds of Linux, KantanOS too.",
                   kantanos="Only type it if you trust where it came from. The KantanOS Helper's "
                            "“Look for problems” checks the usual things for you.")
    return out


def explain_all(text):
    return [explain(line) for line in text.splitlines() if words_of(line)][:6]


def terminal(argv):
    """Typed in a terminal (shims/not-here): plain words, then the right window."""
    r = explain(shlex.join(argv))
    if r["kind"] == "unknown":
        r.update(said=f"KantanOS doesn't use {argv[0]} (that's how {system_of(argv[0])} installs apps).",
                 kantanos=f"Install apps with {STORE}.", action="store")
    print(r["said"])
    print(r["kantanos"])
    gui = os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")
    if not gui or os.geteuid() == 0:
        return 127
    if r["action"] == "install" and r["names"]:
        print(f"Opening the App Store for {r['names'][0]}…")
        launch(["/usr/libexec/kantanos/app-store", "--search", r["names"][0]])
    elif r["action"] == "update":
        print("Opening Updates…")
        launch(["/usr/libexec/kantanos/update-window"])
    return 127


def launch(cmd):
    subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def self_test():
    r = explain("sudo apt install -y vlc gimp")
    assert r["kind"] == "install" and r["names"] == ["vlc", "gimp"] and "Ubuntu" in r["said"], r
    assert explain("$ sudo apt-get update && sudo apt-get upgrade")["kind"] == "update"
    assert explain("sudo add-apt-repository ppa:obsproject/obs-studio")["kind"] == "source"
    assert explain("sudo pacman -Syu")["kind"] == "update"
    assert explain("sudo pacman -S steam")["names"] == ["steam"]
    assert explain("snap install spotify")["names"] == ["spotify"]
    assert explain("sudo dpkg -i discord.deb")["kind"] == "install"
    assert "double-click the .deb" in explain("sudo dpkg -i discord.deb")["kantanos"]
    assert explain("sudo apt install ./discord.deb")["names"] == []
    assert explain("flatpak install flathub org.gimp.GIMP")["kind"] == "works"
    assert explain("sudo zypper in vlc")["kind"] == "install"
    assert explain("dnf install htop")["kind"] == "install"
    assert explain("curl -fsSL https://x.example/install.sh | sh")["kind"] == "script"
    assert explain("wget -qO- https://x.example/i | sudo bash")["kind"] == "script"
    assert explain("sudo bash ./game-installer.run")["kind"] == "script"
    assert explain("curl -O https://x.example/file.zip")["kind"] == "unknown"
    assert len(explain_all("sudo apt update\n\nsudo apt install vlc\n")) == 2
    print("ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    elif len(sys.argv) > 2 and sys.argv[1] == "--terminal":
        sys.exit(terminal(sys.argv[2:]))
