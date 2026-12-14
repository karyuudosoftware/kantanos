# 7. Technical appendix

For people who build KantanOS, change it, or want to know how it works.

## How it's built

KantanOS is a **bootc / OSTree container image** built on Bazzite
(`ghcr.io/ublue-os/bazzite-nvidia-open`, plus an edition on `bazzite-nvidia` for GTX 900/1000
cards). `Containerfile` + `build_files/build.sh` add packages and settings; `system_files/` is
copied onto `/`. GitHub Actions (`.github/workflows/build.yml`) builds, checks
(`tools/verify-image.sh`), signs (cosign) and publishes it to `ghcr.io/karyuudosoftware/kantanos`
on every push and daily.

Installed PCs update with `uupd` (daily) and `bootc upgrade`; `bootc rollback` goes back.
`/usr` is read-only (composefs); `/etc` and `/var` are writable and kept across updates.
`/usr/local` and `/opt` live in `/var`.

## The installer ISO

`tools/iso/make-iso.sh` (Fedora) or `tools/iso/make-usb.sh` (any Linux PC with podman) build an
Anaconda ISO with bootc-image-builder, then `tools/iso/brand-iso.sh` names it KantanOS.
`.github/workflows/iso.yml` builds it on GitHub (`tools/iso/ci-iso.sh`) weekly or on demand.

## Setup programs (script-install)

`/usr/libexec/kantanos/script-install` runs a `.sh`/`.run` installer as root inside a private
mount namespace where `/usr` and `/etc` are overlayfs mounts (lower = the real folder, upper =
`/var/lib/kantanos/capture/<job>/`). `systemctl` is replaced by a recorder; `dnf`, `yum`,
`rpm -i`, `rpm-ostree`, `apt`… stop the run. Afterwards new files move from `/usr/<path>` to
`/usr/local/<path>` (systemd units, udev rules, tmpfiles, sysusers and D-Bus policy to `/etc`),
text references to the old paths are rewritten, `/etc` files are copied in (replaced originals
kept), units are enabled and started, and a record of every file is written to
`/var/lib/kantanos/installed-programs/<name>.json` for Uninstall. Known limits: programs with
`/usr/...` paths compiled into binaries, kernel modules, and polkit actions can't be relocated.

`kantanos-new-programs.path` runs `script-install --scan` when `/opt` or `/usr/local` change, and
adds app menu entries for windowed programs that have none.

## Building it yourself

See the repository's `README.md`: build the image with podman, check it with
`tools/verify-image.sh`, make an ISO with `tools/iso/make-usb.sh`. To publish your own, set
`tools/registry.conf` and make a signing key (`tools/signing/make-key.sh`).
