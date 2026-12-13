#!/bin/bash
# Root, in the VM: details on start-up failures seen in the health report.
for u in systemd-logind accounts-daemon tuned cardwired; do
    echo "===== $u: now $(systemctl is-active $u)"
    journalctl -b -u $u --no-pager -o short-monotonic | head -14
done
echo "===== who opens /root"
journalctl -b --no-pager -o short-monotonic | grep -B2 "Failed to open path '/root'" | head -15
echo "===== boot timeline around logind"
journalctl -b --no-pager -o short-monotonic | grep -E 'logind|Watchdog|timed out|Timed out' | head -20
echo "===== mandb"; systemctl cat fedora-atomic-desktop-mandb-update.service 2>/dev/null | grep -E 'Exec|Nice|IO|Wanted|After'
echo "===== os-release"; grep -E 'KANTAN|PRETTY|VERSION=' /usr/lib/os-release
