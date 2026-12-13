#!/bin/bash
# Runs in the test VM as the signed-in test user (serial.py --script). Scenarios that broke or
# could break KantanOS. Usage: guest-scenarios.sh <scenario>
#   offline    (host has cut the network) apps that use the internet must not crash or hang
#   diskfull   home nearly full: apps and settings saves must not crash
#   clock      clock far in the future, then back: timers and downloads must not break
#   files      double-click installs of every download type, in windows, without clicks (screenshots)
#   shims      typing apt/dnf/pacman/snap/curl|sh in a terminal gives plain words, no damage
#   wayland    which wayland socket (for host scripts)
export XDG_RUNTIME_DIR=/run/user/$(id -u)
W=$(systemctl --user show-environment | sed -n 's/^WAYLAND_DISPLAY=//p'); [ -n "$W" ] || W=$(ls $XDG_RUNTIME_DIR | grep -m1 '^wayland-[0-9]$')
E=(-E WAYLAND_DISPLAY=$W -E QT_QPA_PLATFORM=wayland)
since=$(date '+%Y-%m-%d %H:%M:%S')

try_app() {   # name, seconds, command...   -> OK/DONE/FAIL line
    local name=$1 secs=$2; shift 2
    local unit="kt-sc-$RANDOM"
    systemd-run --user --quiet --unit=$unit -p ExitType=cgroup "${E[@]}" "$@" 2>/dev/null
    sleep "$secs"
    local st=$(systemctl --user show $unit -p ActiveState --value) r=$(systemctl --user show $unit -p Result --value)
    local c=$(systemctl --user show $unit -p ExecMainStatus --value)
    if [ "$st" = active ]; then echo "OK    $name (open, not stuck crashing)"
    elif [ "$r" = success ] && [ "$c" = 0 ]; then echo "DONE  $name"
    else echo "FAIL  $name result=$r exit=$c"; journalctl --user -u $unit --no-pager -o cat | tail -10 | sed 's/^/      /'; fi
    systemctl --user stop $unit 2>/dev/null; systemctl --user reset-failed $unit 2>/dev/null
}

crashes() { echo "== crashes"; coredumpctl list --since "$since" --no-legend 2>/dev/null; }

SC=${1:-$(cat ~/.kt-scenario 2>/dev/null)}
case "$SC" in
wayland) echo "$W";;
offline)
    echo "== network: $(nmcli -t -f STATE general 2>/dev/null)"
    try_app "App Store search" 30 /usr/libexec/kantanos/app-store --search firefox
    try_app "Helper" 20 /usr/libexec/kantanos/helper
    try_app "Watch TV" 30 /usr/libexec/kantanos/tv
    try_app "Welcome" 20 /usr/libexec/kantanos/welcome
    try_app "Updates window" 25 /usr/libexec/kantanos/update-window
    try_app "Install Claude (no internet)" 60 /usr/libexec/kantanos/ubuntu-apps claude
    try_app "Find an app" 20 /usr/libexec/kantanos/app-install --find vlc
    crashes;;
diskfull)
    avail=$(df --output=avail -k "$HOME" | tail -1)
    fill=$(( (avail - 20*1024) / 1024 ))
    echo "== filling home: ${fill} MB, leaving ~20 MB"
    fallocate -l ${fill}M "$HOME/kt-fill.bin" || dd if=/dev/zero of="$HOME/kt-fill.bin" bs=1M count=$fill status=none
    df -h "$HOME" | tail -1
    try_app "App Store" 30 /usr/libexec/kantanos/app-store
    try_app "Helper" 20 /usr/libexec/kantanos/helper
    try_app "Welcome" 20 /usr/libexec/kantanos/welcome
    try_app "Kan-chan settings save" 20 /usr/libexec/kantanos/kanchan
    try_app "Backup" 20 /usr/libexec/kantanos/backup
    echo "-- desktop-check with a full disk"; timeout 60 /usr/libexec/kantanos/desktop-check; echo "exit $?"
    rm -f "$HOME/kt-fill.bin"
    df -h "$HOME" | tail -1
    crashes;;
clock)
    echo "== clock now: $(date)"
    echo kantan | sudo -S date -s '2031-06-01 12:00' >/dev/null
    try_app "App Store (clock in 2031)" 30 /usr/libexec/kantanos/app-store --search vlc
    try_app "Helper (clock in 2031)" 20 /usr/libexec/kantanos/helper
    echo kantan | sudo -S systemctl restart chronyd 2>/dev/null; echo kantan | sudo -S chronyc -a makestep >/dev/null 2>&1
    sleep 5; echo "== clock back: $(date)"
    systemctl --user list-timers --all --no-legend | head -12
    crashes;;
files)
    D=$HOME/Downloads/kt-files; rm -rf "$D"; mkdir -p "$D/s/ZedGame-1.2" "$D/s/foo-1.0" "$D/s/pics"
    printf '#!/bin/sh\necho hi\n' > "$D/s/ZedGame-1.2/ZedGame"; chmod +x "$D/s/ZedGame-1.2/ZedGame"
    tar -czf "$D/ZedGame-1.2-linux-x86_64.tar.gz" -C "$D/s" ZedGame-1.2
    printf '#!/bin/sh\n' > "$D/s/foo-1.0/configure"; chmod +x "$D/s/foo-1.0/configure"; touch "$D/s/foo-1.0/Makefile.in"
    tar -cJf "$D/foo-1.0.tar.xz" -C "$D/s" foo-1.0
    printf '#!/bin/bash\necho hi\n' > "$D/setup-test.sh"; cp "$D/setup-test.sh" "$D/NVIDIA-Linux-x86_64-580.95.05.run"
    touch "$D/spotify_1.2.31.snap" "$D/broken.tar.gz"
    printf '[Flatpak Ref]\nName=org.gnome.Calculator\nTitle=Calculator\nBranch=stable\nUrl=https://dl.flathub.org/repo/\nIsRuntime=false\n' > "$D/Calculator.flatpakref"
    head -c 100 /dev/urandom > "$D/broken.rpm"; head -c 100 /dev/urandom > "$D/broken.deb"; head -c 100 /dev/urandom > "$D/broken.AppImage"
    for f in "$D"/*.*; do
        b=$(basename "$f")
        echo "-- $b: opens with $(XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 xdg-mime query default "$(xdg-mime query filetype "$f")")"
        systemd-run --user --quiet --wait --collect -p RuntimeMaxSec=45 "${E[@]}" -E KANTAN_WINDOW_SHOT=/tmp/kt-shot-$b.png:3 \
            /usr/libexec/kantanos/app-install "$f" >/dev/null 2>&1
        echo "   result: $( [ -f /tmp/kt-shot-$b.png ] && echo window || echo no-window)"
    done
    echo "-- real install of the compressed-folder app"
    python3 - "$D/ZedGame-1.2-linux-x86_64.tar.gz" <<'PY'
import importlib.machinery, importlib.util, sys
loader = importlib.machinery.SourceFileLoader("ai", "/usr/libexec/kantanos/app-install")
spec = importlib.util.spec_from_loader("ai", loader); m = importlib.util.module_from_spec(spec); loader.exec_module(m)
items = m.tar_listing(sys.argv[1]); kind, member = m.tar_plan(items, "ZedGame"); print("plan", kind, member)
print("installed", m.install_tarball(sys.argv[1], items, member, "ZedGame"))
PY
    grep -E '^(Name|Exec)=' ~/.local/share/applications/folder-zedgame.desktop
    rm -rf ~/Applications/ZedGame ~/.local/share/applications/folder-zedgame.desktop
    crashes;;
shims)
    for c in "apt install vlc" "pacman -S steam" "snap install spotify" "dpkg -i x.deb" "apt-get upgrade"; do
        echo "-- $c"; timeout -s KILL 20 env -u WAYLAND_DISPLAY -u DISPLAY bash -lc "$c" 2>&1 </dev/null | grep -v '^Opening' | head -3
    done
    echo "-- rpm-ostree still works for experts: $(rpm-ostree --version | head -1)";;
*) echo "unknown scenario";;
esac
