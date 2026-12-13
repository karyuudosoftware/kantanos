#!/bin/bash
# Test user, in the VM: the dock's launchers and whether each one has a real menu entry and icon.
f=~/.config/plasma-org.kde.plasma.desktop-appletsrc
grep -h '^launchers=' "$f" | head -2 | tr ',' '\n' | sed 's/^launchers=//' | while read -r l; do
    id=${l#applications:}
    p=""
    for dir in ~/.local/share/applications /usr/share/applications /var/lib/flatpak/exports/share/applications; do
        [ -f "$dir/$id" ] && p="$dir/$id" && break
    done
    if [ -z "$p" ]; then echo "MISSING  $l"; continue; fi
    icon=$(grep -m1 '^Icon=' "$p" | cut -d= -f2-)
    found=$(find /usr/share/icons /var/lib/flatpak/exports/share/icons ~/.local/share/icons -name "$icon.*" 2>/dev/null | head -1)
    echo "OK       $id  icon=$icon  $( [ -n "$found" ] || [ -f "$icon" ] && echo found || echo ICON-NOT-FOUND)"
done
echo "== flatpaks installed so far"; flatpak list --app --columns=application 2>/dev/null
echo "== starter apps service"; systemctl status kantanos-flatpak-setup --no-pager 2>/dev/null | sed -n 1,5p
