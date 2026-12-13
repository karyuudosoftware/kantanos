#!/bin/bash
# Which KantanOS first sign-in windows are running now
pgrep -af 'kantanos/modes|kantanos/welcome|kantanos/power-settings' | cut -c1-120
echo "network: $(nmcli -t -f STATE general 2>/dev/null)"
