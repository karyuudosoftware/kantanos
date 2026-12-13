#!/bin/bash
# Turns an image (default: the published one) into a VM disk with the throwaway test account from
# tools/vm/config.toml, and copies it to output/vm/disk.qcow2 for QEMU on Windows.
# Uses the same pinned image builder as tools/iso/make-iso.sh (its newer releases refuse the base).
set -euo pipefail
IMG=${1:-ghcr.io/karyuudosoftware/kantanos:latest}
ROOT=/mnt/s/Claude_App_Projects/kantanos-tiles
OUT=/root/kantan-out
BIB=quay.io/centos-bootc/bootc-image-builder@sha256:dab86ee6b46dcade411b37f4e70b07d93b6a06da0dbfec6fe89247a220e0d9f8
rm -rf "$OUT" && mkdir -p "$OUT"
sed 's/\r$//' "$ROOT/tools/vm/config.toml" > "$OUT/config.toml"
podman pull -q "$IMG" >/dev/null
podman run --rm --privileged \
    --security-opt label=type:unconfined_t \
    -v "$OUT":/output \
    -v "$OUT/config.toml":/config.toml:ro \
    -v /var/lib/containers/storage:/var/lib/containers/storage \
    "$BIB" --type qcow2 --rootfs btrfs "$IMG" > /root/disk.log 2>&1 || { tail -30 /root/disk.log; exit 1; }
mkdir -p "$ROOT/output/vm"
cp "$OUT/qcow2/disk.qcow2" "$ROOT/output/vm/disk.qcow2"
cp "$OUT/qcow2/disk.qcow2" "$ROOT/output/vm/disk-pristine.qcow2"
ls -la "$ROOT/output/vm"
