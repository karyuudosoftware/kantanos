# Video tutorials: plans

Two videos, recorded on a real PC (screen capture with OBS Studio, which is in the App Store).
Keep the words plain; show the mouse; no typed commands in the main video.

## 1. "KantanOS: from download to desktop" (about 12 minutes)

1. **What KantanOS is** (1 min): the desktop, Kan-chan saying hello; "free, easy, safe updates".
2. **Download** (1 min): the download page, the ISO and its `.sha256` file.
3. **Make the USB stick** (2 min): Rufus on Windows (DD image mode), Impression on Linux.
4. **Start from the stick** (1 min): the boot menu key (F12 and friends), picking the stick,
   "Install KantanOS".
5. **Install** (2 min): language, the drive (warning: it's erased; Windows on another drive is
   left alone), your account, Begin installation, restart.
6. **First start** (1 min): Kan-chan's hello page, Wi-Fi, the "All set!" page.
7. **The Welcome tour** (2 min): all five pages; install one app with one click.
8. **Everyday things** (2 min): the App Store, the Start Screen and a live camera tile, asking
   Kan-chan (⊞ Win + K), double-clicking a downloaded file, Undo the last update.

## 2. "Building KantanOS yourself" (advanced, about 15 minutes)

1. The repository: `Containerfile`, `build_files/build.sh`, `system_files/`, `tools/`.
2. Forking it and setting `tools/registry.conf`; making a signing key; the `SIGNING_SECRET`
   repository secret; making the package public.
3. A push → GitHub Actions builds, checks (`verify-image.sh`) and publishes the image.
4. The installer ISO: `tools/iso/make-usb.sh` on a Linux PC, or the "Build the installer ISO"
   workflow on GitHub (and where it uploads).
5. Changing something small (a wallpaper, a Welcome text), pushing, and watching a PC update.
