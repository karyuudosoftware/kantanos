#!/bin/bash
# Starts the image's systemd in a container (no kernel, no screen) and lists the services that
# failed, KantanOS ones first. Not every base service can work in a container; read the list.
IMG=${1:-localhost/kantanos-test:latest}
podman rm -f kt-boot >/dev/null 2>&1
podman run -d --name kt-boot --privileged --systemd=always --tmpfs /tmp --tmpfs /run \
    --network none "$IMG" /sbin/init >/dev/null || exit 1
sleep 120
echo "== state: $(podman exec kt-boot systemctl is-system-running 2>&1)"
echo "== failed system units"
podman exec kt-boot systemctl --failed --no-legend --plain 2>&1
echo "== KantanOS system units"
podman exec kt-boot bash -c 'systemctl list-units --all --no-legend --plain "kantanos-*" 2>&1'
echo "== logs of failed KantanOS units"
for u in $(podman exec kt-boot systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}' | grep kantanos); do
    echo "--- $u"; podman exec kt-boot journalctl -u "$u" -b --no-pager -n 25 2>&1
done
echo "== jobs still waiting"
podman exec kt-boot systemctl list-jobs --no-legend 2>&1 | head
podman rm -f kt-boot >/dev/null
