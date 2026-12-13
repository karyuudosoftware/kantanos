#!/bin/bash
# Test user: open one app (command in ~/.kt-open) in its own service and leave it open for a screenshot.
export XDG_RUNTIME_DIR=/run/user/$(id -u)
W=$(systemctl --user show-environment | sed -n 's/^WAYLAND_DISPLAY=//p'); [ -n "$W" ] || W=$(ls $XDG_RUNTIME_DIR | grep -m1 '^wayland-[0-9]$')
systemctl --user stop kt-open 2>/dev/null; systemctl --user reset-failed kt-open 2>/dev/null
systemd-run --user --quiet --unit=kt-open -p ExitType=cgroup -E WAYLAND_DISPLAY=$W -E QT_QPA_PLATFORM=wayland bash -c "$(cat ~/.kt-open)"
echo started
