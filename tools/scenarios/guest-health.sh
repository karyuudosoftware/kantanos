#!/bin/bash
# Runs in the test VM as root (serial.py --root-script). One health report for the current boot.
echo "== state: $(systemctl is-system-running)"
echo "== image"; bootc status --format humanreadable 2>/dev/null | grep -E 'Booted|Image|Version|Rollback|Staged' | head -8
echo "== failed system units"; systemctl --failed --no-legend --plain
for u in $(systemctl --failed --no-legend --plain | awk '{print $1}'); do
    echo "--- $u"; journalctl -b -u "$u" --no-pager -n 12 -o cat
done
echo "== failed user units (test user)"
uid=$(id -u kantan 2>/dev/null)
[ -n "$uid" ] && [ -S /run/user/$uid/bus ] && sudo -u kantan XDG_RUNTIME_DIR=/run/user/$uid systemctl --user --failed --no-legend --plain
echo "== KantanOS units not ok"
systemctl list-units --all --no-legend --plain 'kantanos-*' | grep -v ' active \| inactive dead\|activating'
echo "== crashes this boot"; coredumpctl list --since "$(uptime -s)" --no-legend 2>/dev/null | tail -15
echo "== slowest starts"; systemd-analyze blame 2>/dev/null | head -8
systemd-analyze 2>/dev/null | head -2
echo "== error lines this boot: $(journalctl -b -p err --no-pager -o cat | wc -l)"
journalctl -b -p err --no-pager -o cat | sed 's/[0-9]\{2,\}/N/g' | sort | uniq -c | sort -rn | head -25
echo "== KantanOS lines with error/Traceback"
journalctl -b --no-pager -o short | grep -i 'kantan' | grep -i 'traceback\|error\|failed\|exception' | tail -20
echo "== space"; df -h / /var /var/home 2>/dev/null | sed 1d
echo "== memory"; free -m | head -2
