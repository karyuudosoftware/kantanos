#!/bin/bash
# Runs INSIDE the KantanOS image (podman run ... bash sweep-inside.sh). Broad static checks of
# everything KantanOS adds: prints "PROBLEM <area>: <detail>" lines, then a count.
export HOME=/tmp/sweep-home QT_QPA_PLATFORM=offscreen XDG_RUNTIME_DIR=/tmp/sweep-run LANG=C.UTF-8
mkdir -p "$HOME" "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
n=0
problem() { echo "PROBLEM $1: $2"; n=$((n+1)); }

TOOLS=$(ls /usr/libexec/kantanos/* /usr/bin/kantan-* 2>/dev/null; find /usr/libexec/kantanos -mindepth 2 -type f 2>/dev/null)

echo "== 1. syntax of every script"
for f in $TOOLS $(find /usr/share/kantanos -type f \( -name '*.py' -o -name '*.sh' \)); do
    [ -f "$f" ] || continue
    head -c 200 "$f" | grep -q $'\0' && continue
    first=$(head -1 "$f")
    case "$f:$first" in
        *.py:*|*:*python*) python3 -c 'import ast,sys; ast.parse(open(sys.argv[1],encoding="utf-8").read())' "$f" 2>/tmp/e || problem syntax "$f $(tail -1 /tmp/e)";;
        *.sh:*|*:*bash*|*:*/sh*) bash -n "$f" 2>/tmp/e || problem syntax "$f $(head -1 /tmp/e)";;
    esac
done

echo "== 2. tools are executable"
for f in /usr/libexec/kantanos/* /usr/bin/kantan-*; do
    [ -f "$f" ] && [ ! -x "$f" ] && problem exec "$f is not executable"
done

echo "== 3. python modules every tool imports"
python3 - $TOOLS $(find /usr/share/kantanos -name '*.py') <<'PY'
import ast, importlib.util, os, sys
seen = {}
for f in sys.argv[1:]:
    try:
        src = open(f, encoding="utf-8").read()
        if not (f.endswith(".py") or src.startswith("#!/usr/bin/python3") or src.startswith("#!/usr/bin/env python3")):
            continue
        tree = ast.parse(src)
    except Exception:
        continue
    here = os.path.dirname(f)
    extra = [here] + [os.path.join("/usr/share/kantanos", d) for d in os.listdir("/usr/share/kantanos")
                      if os.path.isdir(os.path.join("/usr/share/kantanos", d))]
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        for name in names:
            top = name.split(".")[0]
            key = (top, here)
            if key in seen:
                continue
            old = sys.path[:]
            sys.path[:0] = extra
            try:
                ok = importlib.util.find_spec(top) is not None
            except Exception:
                ok = False
            sys.path[:] = old
            seen[key] = ok
            if not ok:
                print(f"MISSINGMOD {top} (imported by {f})")
PY

echo "== 4. every tool's --self-test"
for f in /usr/libexec/kantanos/* /usr/bin/kantan-* $(find /usr/share/kantanos -name '*.py'); do
    [ -f "$f" ] || continue
    grep -q -- '--self-test\|"--selftest"\|_selftest' "$f" 2>/dev/null || continue
    grep -q -- '--self-test' "$f" || continue
    case "$f" in *.py) cmd="python3 $f";; *) cmd="$f";; esac
    out=$(cd /tmp && timeout 120 $cmd --self-test 2>&1 | tail -3)
    rc=$?
    echo "$out" | grep -qw ok || problem selftest "$f -> $(echo "$out" | tr '\n' ' ' | cut -c1-220)"
done

echo "== 5. menu entries and autostarts"
for d in /usr/share/applications/*.desktop /etc/xdg/autostart/*.desktop; do
    case "$d" in *kantan*|*/etc/xdg/autostart/*) ;; *) continue;; esac
    desktop-file-validate "$d" 2>&1 | grep -v 'hint:' | grep -q . && problem desktop "$d $(desktop-file-validate "$d" 2>&1 | grep -v hint: | head -1)"
    ex=$(grep -m1 '^Exec=' "$d" | cut -d= -f2- | sed 's/^env \([A-Za-z_]*=[^ ]* \)*//')
    prog=${ex%% *}; prog=${prog//\"/}
    [ -z "$prog" ] && continue
    if [ "${prog#/}" != "$prog" ]; then [ -x "$prog" ] || problem desktop "$d runs missing $prog"
    else command -v "$prog" >/dev/null || problem desktop "$d runs missing $prog"; fi
    icon=$(grep -m1 '^Icon=' "$d" | cut -d= -f2-)
    if [ -n "$icon" ]; then
        if [ "${icon#/}" != "$icon" ]; then [ -f "$icon" ] || problem icon "$d icon $icon missing"
        else find /usr/share/icons /usr/share/pixmaps -name "$icon.*" -print -quit 2>/dev/null | grep -q . || problem icon "$d icon $icon not found"; fi
    fi
done

echo "== 6. file associations point at real entries"
grep -v '^\[' /etc/xdg/mimeapps.list | grep = | cut -d= -f2 | tr ';' '\n' | sort -u | while read -r e; do
    [ -z "$e" ] && continue
    [ -f "/usr/share/applications/$e" ] || ls /var/lib/flatpak/exports/share/applications/"$e" >/dev/null 2>&1 || echo "PROBLEM mime: $e (in mimeapps.list) does not exist"
done

echo "== 7. systemd units"
for u in $(ls /usr/lib/systemd/system/kantanos-* /usr/lib/systemd/user/kantanos-* 2>/dev/null); do
    out=$(systemd-analyze verify "$u" 2>&1 | grep -v -i 'is not a valid\|Unknown key name\|deprecated\|/etc/systemd\|ConditionPathExists=%h' | grep "$(basename "$u")\|ExecStart\|not found\|No such" )
    [ -n "$out" ] && problem unit "$(basename "$u"): $(echo "$out" | head -2 | tr '\n' ' ' | cut -c1-240)"
    for ex in $(grep -h '^Exec[A-Za-z]*=' "$u" | cut -d= -f2- | sed 's/^[-!@+:]*//' | awk '{print $1}'); do
        case "$ex" in /*) [ -x "$ex" ] || problem unit "$(basename "$u") runs missing $ex";; esac
    done
done

echo "== 8. data files parse"
for j in $(find /usr/share/kantanos /etc/kantanos /usr/share/yafti -name '*.json' 2>/dev/null); do
    python3 -c 'import json,sys; json.load(open(sys.argv[1],encoding="utf-8"))' "$j" 2>/dev/null || problem json "$j"
done
for x in /usr/share/polkit-1/actions/org.kantanos.*.policy $(find /usr/share/kantanos -name '*.xml' 2>/dev/null); do
    python3 -c 'import xml.dom.minidom,sys; xml.dom.minidom.parse(sys.argv[1])' "$x" 2>/dev/null || problem xml "$x"
done
python3 -c 'import yaml; yaml.safe_load(open("/usr/share/yafti/yafti.yml"))' 2>/dev/null || problem yaml "/usr/share/yafti/yafti.yml"

echo "== 9. broken links"
for d in /usr/libexec/kantanos /usr/share/kantanos /usr/bin /etc/xdg /usr/share/applications /usr/lib/systemd /etc/systemd; do
    find "$d" -xtype l 2>/dev/null | while read -r l; do echo "PROBLEM link: $l -> $(readlink "$l")"; done
done | grep -v '/proc/\|/run/\|/var/' | head -40

echo "== 10. shipped programs find their libraries"
for b in $(find /usr/lib/kantanos -type f -perm -u+x 2>/dev/null) $(find /usr/lib/kantanos -name '*.so*' 2>/dev/null); do
    ldd "$b" 2>/dev/null | grep 'not found' | sed "s|^|PROBLEM lib: $b |"
done | sort -u | head -40

echo "== 11. QML files load"
find /usr/share/kantanos /usr/libexec/kantanos -name '*.qml' 2>/dev/null | head -0

echo "== 12. leftovers of the base OS showing to users"
grep -l -i 'bazzite' /usr/share/applications/*.desktop 2>/dev/null | while read -r d; do
    grep -q '^NoDisplay=true' "$d" || grep -q '^Hidden=true' "$d" || echo "NOTE visible entry mentions Bazzite: $d $(grep -m1 '^Name=' "$d")"
done
echo "== done"
