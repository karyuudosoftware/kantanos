#!/bin/bash
# Builds the installer ISO from the PUBLISHED image (ghcr.io/…/kantanos:latest), the same way
# tools/iso/make-usb.sh does on a Linux PC, for GitHub Actions (.github/workflows/iso.yml).
# Needs only podman: the ISO tools run in a throwaway Fedora container.
#   sudo bash tools/iso/ci-iso.sh <work folder> <output folder>
# Leaves <output>/KantanOS-<version>-x86_64-<date>.iso, its .sha256 and verify.log.
set -euo pipefail
WORK=${1:?work folder}
DEST=${2:?output folder}
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
. "$ROOT/tools/image-ref.sh"
test -n "$KANTAN_IMAGE" || { echo "tools/registry.conf has no KANTAN_IMAGE"; exit 1; }
STORAGE=$(podman info --format '{{.Store.GraphRoot}}')
mkdir -p "$WORK" "$DEST"
say() { echo "== $* ($(date -u +%H:%M))"; }

say "pulling $KANTAN_IMAGE:latest"
podman pull -q "$KANTAN_IMAGE:latest" >/dev/null
say "checking the image"
bash "$ROOT/tools/verify-image.sh" "$KANTAN_IMAGE:latest" > "$DEST/verify.log" 2>&1 || {
    grep '^FAIL' "$DEST/verify.log" || true
    echo "The image checks failed: no ISO (see verify.log)"; exit 1; }
grep -c '^PASS' "$DEST/verify.log" | sed 's/^/checks passed: /'

TOOLS="dnf5 -y -q install xorriso mtools cpio gawk squashfs-tools isomd5sum librsvg2-tools fontconfig google-noto-sans-cjk-fonts rsms-inter-fonts python3 util-linux >/dev/null"
in_tools() {
    podman run --rm --privileged --security-opt label=disable -v "$ROOT":/repo -v "$WORK":/out \
        registry.fedoraproject.org/fedora:45 bash -c "$TOOLS && $1"
}
say "installer settings"
in_tools "bash /repo/tools/iso/make-iso-config.sh /out/config.toml"
BIB=$(grep -o 'quay.io/centos-bootc/bootc-image-builder@sha256:[0-9a-f]*' "$HERE/make-iso.sh")
say "building the ISO (20-40 minutes)"
podman run --rm --privileged --security-opt label=type:unconfined_t \
    -v "$WORK":/output -v "$WORK/config.toml":/config.toml:ro \
    -v "$STORAGE":/var/lib/containers/storage \
    "$BIB" --type anaconda-iso --rootfs btrfs "$KANTAN_IMAGE:latest" > "$DEST/iso.log" 2>&1 \
    || { tail -40 "$DEST/iso.log"; exit 1; }
VERSION=$(podman run --rm --entrypoint bash "$KANTAN_IMAGE:latest" -c '. /usr/lib/os-release; echo $KANTAN_VERSION')
NAME="KantanOS-$VERSION-x86_64-$(date -u +%F).iso"
say "branding $NAME"
in_tools "bash /repo/tools/iso/brand-iso.sh /out/bootiso/install.iso /out/$NAME $VERSION"
rm -rf "$WORK/bootiso"
mv "$WORK/$NAME" "$DEST/$NAME"
( cd "$DEST" && sha256sum "$NAME" > "$NAME.sha256" && cat "$NAME.sha256" )
echo "$NAME" > "$DEST/latest-name"
say "ISO ready: $DEST/$NAME ($(du -h "$DEST/$NAME" | cut -f1))"
