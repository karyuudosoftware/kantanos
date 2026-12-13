#!/bin/bash
# Runs in the test VM as the signed-in test user (serial.py --script), with the desktop open.
# Opens every KantanOS app from its menu entry, one at a time, in its own service, and reports
# the ones that crash or quit by themselves within 25 seconds. Optional: LANG to try, e.g. ja_JP.UTF-8
TRY_LANG=${1:-$(cat ~/.kt-lang 2>/dev/null)}
export XDG_RUNTIME_DIR=/run/user/$(id -u)
W=$(systemctl --user show-environment | sed -n 's/^WAYLAND_DISPLAY=//p'); [ -n "$W" ] || W=$(ls $XDG_RUNTIME_DIR | grep -m1 '^wayland-[0-9]$')
[ -n "$W" ] || { echo "no desktop session (no wayland socket)"; exit 1; }
# Entries that act at once (restart, shut down, force quit, remove things) or need a file
SKIP='restart|reboot|shutdown|windows-boot|force-quit|uninstall|remove|kantanos-app-install|android-install|windows-program|ubuntu-apps|logout|lock|kantanos-update-now|undo'
since=$(date '+%Y-%m-%d %H:%M:%S')
for d in /usr/share/applications/kantanos-*.desktop /usr/share/applications/org.kantanos.*.desktop; do
    [ -f "$d" ] || continue
    name=$(basename "$d" .desktop)
    echo "$name" | grep -Eq "$SKIP" && { echo "SKIP  $name"; continue; }
    ex=$(grep -m1 '^Exec=' "$d" | cut -d= -f2- | sed 's/ %[fFuUick]//g')
    [ -n "$ex" ] || continue
    unit="kt-app-$RANDOM"
    envs=(-E WAYLAND_DISPLAY=$W -E QT_QPA_PLATFORM=wayland -E XDG_SESSION_TYPE=wayland)
    [ -n "$TRY_LANG" ] && envs+=(-E LANG=$TRY_LANG -E LC_ALL=$TRY_LANG)
    systemd-run --user --quiet --unit=$unit -p ExitType=cgroup "${envs[@]}" bash -c "$ex" 2>/dev/null
    sleep 25
    state=$(systemctl --user show $unit -p ActiveState --value 2>/dev/null)
    result=$(systemctl --user show $unit -p Result --value 2>/dev/null)
    code=$(systemctl --user show $unit -p ExecMainStatus --value 2>/dev/null)
    if [ "$state" = active ]; then echo "OK    $name (still open)"
    elif [ "$result" = success ] && [ "$code" = 0 ]; then echo "DONE  $name (finished by itself, exit 0)"
    else
        echo "FAIL  $name state=$state result=$result exit=$code  ($ex)"
        journalctl --user -u $unit --no-pager -o cat | grep -v '^$' | tail -12 | sed 's/^/      /'
    fi
    systemctl --user stop $unit 2>/dev/null; systemctl --user reset-failed $unit 2>/dev/null
    sleep 2
done
echo "== crashes during the run"
coredumpctl list --since "$since" --no-legend 2>/dev/null
