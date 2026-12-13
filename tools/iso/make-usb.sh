#!/bin/bash
# Makes a KantanOS installer on a Linux PC (KantanOS or another Fedora atomic system; no WSL):
#   1. waits for GitHub's "Build KantanOS" run of the newest commit on main to finish
#   2. pulls the published image and checks it is that commit (its What's new matches this folder)
#   3. runs tools/verify-image.sh on it (report only)
#   4. builds the installer ISO (bootc-image-builder) and brands it (brand-iso.sh) into output/iso
#   5. writes it to the one USB stick that is plugged in and reads it back to check it
# The tools the ISO steps need (fonts, rsvg-convert, isomd5sum...) come in a throwaway Fedora
# container, so nothing is installed on the PC itself.
# Usage:  bash tools/iso/make-usb.sh [--no-usb] [--no-wait]     (asks for the password once)
# The log is output/iso/make-usb.log; output/iso/make-usb.status says how it ended.
set -euo pipefail
[ "$(id -u)" = 0 ] || exec sudo bash "$0" "$@"

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
DEST="$ROOT/output/iso"
mkdir -p "$DEST"
LOG="$DEST/make-usb.log"
STATUS="$DEST/make-usb.status"
exec > >(tee "$LOG") 2>&1
WRITE_USB=1; WAIT=1
for a in "$@"; do
    case "$a" in --no-usb) WRITE_USB=0 ;; --no-wait) WAIT=0 ;; *) echo "unknown option $a"; exit 2 ;; esac
done
say() { echo "== $(date +%H:%M:%S)  $*"; }
fail() { say "STOPPED: $*"; echo "STOPPED $(date '+%F %H:%M'): $*" > "$STATUS"; exit 1; }
echo "RUNNING since $(date '+%F %H:%M')" > "$STATUS"

. "$HERE/../image-ref.sh"
[ -n "$KANTAN_IMAGE" ] || fail "tools/registry.conf has no image address"
REPO=karyuudosoftware/kantanos
USER_NAME="${SUDO_USER:-}"
GH=$(command -v gh || echo /home/linuxbrew/.linuxbrew/bin/gh)
as_user() { sudo -u "$USER_NAME" env HOME="$(getent passwd "$USER_NAME" | cut -d: -f6)" GH_PAGER=cat PAGER=cat "$@"; }

# ---- the USB stick: exactly one removable USB disk between 8 and 256 GB, chosen before waiting
USB=""
if [ "$WRITE_USB" = 1 ]; then
    mapfile -t sticks < <(lsblk -dnbo NAME,TRAN,RM,SIZE,TYPE | awk '$2=="usb" && $3==1 && $5=="disk" && $4>=8e9 && $4<=256e9 {print $1}')
    [ "${#sticks[@]}" -eq 1 ] || fail "expected one USB stick, found ${#sticks[@]} (${sticks[*]:-none}); unplug the others or use --no-usb"
    USB=/dev/${sticks[0]}
    # never a disk the running system uses
    lsblk -nro MOUNTPOINT "$USB" | grep -qxE '/|/boot|/boot/efi|/var|/var/home|/sysroot|\[SWAP\]' && fail "$USB holds the running system"
    say "USB stick: $USB  $(lsblk -dno MODEL,SIZE "$USB" | xargs)"
fi

# ---- 1. wait for GitHub's build of the newest commit
SHA=$(as_user "$GH" api "repos/$REPO/commits/main" --jq .sha) || fail "can't reach GitHub (is gh signed in?)"
say "newest commit on main: ${SHA:0:7}"
if [ "$WAIT" = 1 ]; then
    for i in $(seq 1 120); do          # up to 2 hours
        line=$(as_user "$GH" run list -R "$REPO" --commit "$SHA" --workflow build.yml \
               --json status,conclusion --jq '.[0] | "\(.status) \(.conclusion)"' 2>/dev/null || echo "unknown")
        case "$line" in
            "completed success") say "GitHub build finished"; break ;;
            completed*) fail "GitHub build of ${SHA:0:7} did not succeed ($line)" ;;
            *) [ $((i % 5)) = 1 ] && say "waiting for GitHub build ($line)"; sleep 60 ;;
        esac
        [ "$i" = 120 ] && fail "GitHub build still not finished after 2 hours"
    done
fi

# ---- 2. the published image, and proof it is this commit
say "pulling $KANTAN_IMAGE:latest"
podman pull -q "$KANTAN_IMAGE:latest" >/dev/null || fail "pull failed"
want=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[0]["id"])' "$ROOT/system_files/usr/share/kantanos/whats-new.json")
podman run --rm --entrypoint grep "$KANTAN_IMAGE:latest" -q "\"$want\"" /usr/share/kantanos/whats-new.json \
    || fail "the published image is older than this folder (no What's new entry $want)"
say "image has this folder's changes ($want)"

# ---- 3. checks (report only)
say "running verify-image.sh"
bash "$ROOT/tools/verify-image.sh" "$KANTAN_IMAGE:latest" > "$DEST/verify.log" 2>&1 || true
FAILS=$(grep -c '^FAIL' "$DEST/verify.log" || true)
say "image checks: $(grep -c '^PASS' "$DEST/verify.log" || true) passed, $FAILS failed (output/iso/verify.log)"
grep '^FAIL' "$DEST/verify.log" || true

# ---- 4. the ISO
OUT=/var/tmp/kantan-iso
IMAGE_ID=$(podman image inspect --format '{{.Id}}' "$KANTAN_IMAGE:latest")
REUSE=0
# an installer built from this same image by a run that stopped later is used again
# (runs from before the image-id note: the installer must be newer than the image itself)
CREATED=$(date -d "$(podman image inspect --format '{{.Created}}' "$KANTAN_IMAGE:latest" | cut -d' ' -f1-3)" +%s 2>/dev/null || echo 9999999999)
if [ -s "$OUT/bootiso/install.iso" ] && { [ "$(cat "$OUT/image-id" 2>/dev/null)" = "$IMAGE_ID" ] ||
     { [ ! -e "$OUT/image-id" ] && [ "$(stat -c %Y "$OUT/bootiso/install.iso")" -gt "$CREATED" ]; }; }; then
    REUSE=1; say "using the installer already built from this image"
    rm -f "$OUT"/KantanOS-*.iso
else
    rm -rf "$OUT" && mkdir -p "$OUT"
fi
TOOLS="dnf5 -y -q install xorriso mtools cpio gawk squashfs-tools isomd5sum librsvg2-tools fontconfig google-noto-sans-cjk-fonts rsms-inter-fonts python3 util-linux >/dev/null"
in_tools() {   # a throwaway Fedora with the ISO tools; privileged for brand-iso's loop mounts
    podman run --rm --privileged --security-opt label=disable -v "$ROOT":/repo -v "$OUT":/out \
        registry.fedoraproject.org/fedora:45 bash -c "$TOOLS && $1"
}
if [ "$REUSE" = 0 ]; then
say "installer settings"
in_tools "bash /repo/tools/iso/make-iso-config.sh /out/config.toml" || fail "make-iso-config.sh failed"
BIB=$(grep -o 'quay.io/centos-bootc/bootc-image-builder@sha256:[0-9a-f]*' "$HERE/make-iso.sh")
say "building the ISO (15-25 minutes)"
podman run --rm --privileged --security-opt label=type:unconfined_t \
    -v "$OUT":/output -v "$OUT/config.toml":/config.toml:ro \
    -v /var/lib/containers/storage:/var/lib/containers/storage \
    "$BIB" --type anaconda-iso --rootfs btrfs "$KANTAN_IMAGE:latest" > "$OUT/iso.log" 2>&1 \
    || { tail -40 "$OUT/iso.log"; fail "bootc-image-builder failed"; }
echo "$IMAGE_ID" > "$OUT/image-id"
fi
VERSION=$(podman run --rm --entrypoint bash "$KANTAN_IMAGE:latest" -c '. /usr/lib/os-release; echo $KANTAN_VERSION')
NAME="KantanOS-$VERSION-x86_64-$(date +%F-%H%M).iso"
say "branding $NAME"
in_tools "bash /repo/tools/iso/brand-iso.sh /out/bootiso/install.iso /out/$NAME $VERSION" || fail "brand-iso.sh failed"
cp "$OUT/$NAME" "$DEST/$NAME"
( cd "$DEST" && sha256sum "$NAME" > "$NAME.sha256" )
chown "$USER_NAME" "$DEST/$NAME" "$DEST/$NAME.sha256" "$DEST/verify.log" 2>/dev/null || true
rm -rf "$OUT"
say "ISO ready: output/iso/$NAME ($(du -h "$DEST/$NAME" | cut -f1))"

# ---- 5. the USB stick
if [ "$WRITE_USB" = 1 ]; then
    [ -b "$USB" ] || fail "the USB stick is gone"
    for p in $(lsblk -nro NAME "$USB" | tail -n +2); do umount "/dev/$p" 2>/dev/null || true; done
    say "writing $USB"
    dd if="$DEST/$NAME" of="$USB" bs=4M oflag=direct conv=fsync status=progress
    sync
    say "reading it back"
    SIZE=$(stat -c %s "$DEST/$NAME")
    cmp -n "$SIZE" "$DEST/$NAME" <(dd if="$USB" bs=4M iflag=direct status=none) || fail "the stick doesn't match the ISO"
    say "the USB stick matches the ISO"
fi
echo "DONE $(date '+%F %H:%M'): $NAME${USB:+ written to $USB and checked}; image checks failed: $FAILS" > "$STATUS"
say "DONE"
