#!/bin/bash
# Which KantanOS file associations (/etc/xdg/mimeapps.list) does KDE's own list override?
podman run --rm --entrypoint bash "${1:-ghcr.io/karyuudosoftware/kantanos:latest}" -c '
sed -n "/Default Applications/,/^\[/p" /etc/xdg/mimeapps.list | grep = | while IFS== read -r m ours; do
    for f in /etc/xdg/kde-mimeapps.list /usr/share/applications/kde-mimeapps.list; do
        o=$(grep -h "^$m=" "$f" 2>/dev/null | head -1 | cut -d= -f2)
        [ -n "$o" ] && [ "$o" != "$ours" ] && echo "OVERRIDDEN $m: ours=$ours  KDE=$o ($f)"
    done
done
echo done'
